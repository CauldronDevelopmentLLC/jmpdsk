'''The Claude login, through the CLI's own commands: "auth status", and in
"auth login" (subscription) in a pseudo-terminal and "auth
logout".  Login prints a sign-in URL; the page the browser lands on after
sign-in shows a code, which goes back to the CLI.  One login at a time; an
abandoned one is killed after TIMEOUT.'''
import importlib.util, json, os, re, shutil, subprocess, threading
from ...core import bump, cond

TIMEOUT = 600
status = {}  # "auth status": loggedIn, authMethod, email, ...
expired = False  # a session failed to authenticate: "auth status" only sees that credentials exist
changed = threading.Event()  # login or logout: check status and limits now
current = None  # the running login: proc, fd, out, url


def cli():
  'The CLI the Agent SDK bundles, else claude on PATH.'
  spec = importlib.util.find_spec('claude_agent_sdk')
  path = spec and os.path.join(os.path.dirname(spec.origin), '_bundled', 'claude')
  return path if path and os.path.isfile(path) else shutil.which('claude') or 'claude'


def subscribed(): return status.get('authMethod') == 'claude.ai'


def refresh():
  'Read the login state again; keep the last one when the CLI fails.'
  try:
    r = subprocess.run([cli(), 'auth', 'status', '--json'], capture_output = True, timeout = 30)
    s = json.loads(r.stdout)
  except (OSError, ValueError, subprocess.SubprocessError): return
  with cond:
    if s != status:
      status.clear(); status.update(s)
      bump('agents')


def info():
  'For /_agents: logged in, how, as whom.'
  i = {k: status.get(k) for k in ('loggedIn', 'authMethod', 'email', 'subscriptionType')}
  return dict(i, loggedIn = i['loggedIn'] and not expired, expired = expired)


AUTH_FAILED = re.compile(r'Failed to authenticate|HTTP 401')

def result(error):
  'A subscription turn ended, with error or None: the login failed, or works.  Hold cond.'
  global expired
  e = bool(AUTH_FAILED.search(error)) if error else False
  if error and not e: return  # another failure tells nothing
  if e != expired:
    expired = e
    bump('agents')


ANSI = re.compile(r'\x1b\][^\x07]*\x07|\x1b\[[0-9;?]*[A-Za-z]')

def read(c):
  'Collect the login output until it exits, then check the login again.'
  while True:
    try: d = os.read(c['fd'], 4096)
    except OSError: d = b''
    if not d: break
    with cond:
      c['out'] += ANSI.sub('', d.decode(errors = 'replace'))
      c['url'] = c['url'] or next(iter(re.findall(r'https://\S+(?=\s)', c['out'])), None)
      cond.notify_all()
  c['proc'].wait()
  os.close(c['fd'])
  with cond:
    if not c['proc'].returncode: result(None)
    cond.notify_all()
  changed.set()


def end(c, why):
  'Kill the login process, and only it.  Hold cond.'
  if c['proc'].poll() is None:
    c['ended'] = why
    c['proc'].kill()


def start():
  'A login, or the one already running.  Hold cond.'
  global current
  if current and current['proc'].poll() is None: return current
  m, s = os.openpty()
  # No browser on the server: the sign-in page opens in the owner's own browser
  env = {k: v for k, v in os.environ.items() if k not in ('DISPLAY', 'WAYLAND_DISPLAY', 'BROWSER')}
  proc = subprocess.Popen([cli(), 'auth', 'login'], stdin = s, stdout = s, stderr = s,
    env = dict(env, TERM = 'dumb'), start_new_session = True)
  os.close(s)
  c = current = dict(proc = proc, fd = m, out = '', url = None, ended = None)
  threading.Thread(target = read, args = (c,), daemon = True).start()
  def expire():
    with cond: end(c, 'The login timed out')
  t = threading.Timer(TIMEOUT, expire)
  t.daemon = True
  t.start()
  return c


def login(q):
  '''Start a login and return its URL (the running one's, if any); with
  "code", give the CLI the code and report how it went; with "cancel", end it.'''
  with cond:
    c = current
    if q.get('cancel'):
      if c: end(c, 'Cancelled')
      return 200, {}
    if 'code' not in q:
      c = start()
      cond.wait_for(lambda: c['url'] or c['proc'].poll() is not None, 30)
      if c['url']: return 200, dict(url = c['url'])
    elif not c: return 409, dict(error = 'No login is running')
    elif c['proc'].poll() is None:
      os.write(c['fd'], q['code'].strip().encode() + b'\r')
      cond.wait_for(lambda: c['proc'].poll() is not None, 60)
    if c['proc'].poll() is None: return 504, dict(error = 'The CLI did not answer')
    if not c['proc'].returncode: return 200, {}
    lines = [l.strip() for l in c['out'].splitlines() if l.strip()]
    return 400, dict(error = c['ended'] or (lines[-1] if lines else 'Login failed'))


def logout(q):
  try: r = subprocess.run([cli(), 'auth', 'logout'], capture_output = True, timeout = 30)
  except (OSError, subprocess.SubprocessError) as e: return 500, dict(error = str(e))
  with cond: result(None)
  changed.set()
  refresh()
  msg = (r.stdout + r.stderr).decode().strip()
  return (500, dict(error = msg or 'Logout failed')) if r.returncode else (200, {})
