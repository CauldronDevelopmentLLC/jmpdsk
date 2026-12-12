'''Requests to the running server: jmpdsk hook, status, statusline, account
and session, and those of jmpdsk artifact.  To $JMPDSK_URL (set in the
sessions and terminals a server starts), else the URL in DIR/url (the last
server started), else https://localhost:8253, with the token; the self-signed
cert.pem, if any, is the CA.'''
import argparse, json, os, ssl, sys, urllib.error, urllib.request
from urllib.parse import quote, urlencode
from . import auth


def base():
  if os.environ.get('JMPDSK_URL'): return os.environ['JMPDSK_URL']
  try:
    with open(os.path.join(auth.DIR, 'url')) as f: return f.read().strip()
  except OSError: return 'https://localhost:8253'


def request(method, path, data = None, timeout = 10):
  cert = os.path.join(auth.DIR, 'cert.pem')
  ctx = ssl.create_default_context(cafile = cert if os.path.exists(cert) else None)
  headers, sid = {'Authorization': 'Bearer ' + auth.token()}, os.environ.get('CLAUDE_CODE_SESSION_ID')
  if sid: headers['X-Jmpdsk-Session'] = sid  # the author of issue changes
  req = urllib.request.Request(base() + path, data, method = method, headers = headers)
  return urllib.request.build_opener(urllib.request.ProxyHandler({}),
    urllib.request.HTTPSHandler(context = ctx)).open(req, timeout = timeout)


def call(method, path, body = None, timeout = 10):
  'A request to the running server: (its URL, the JSON answer).  Exits on errors.'
  url = base()
  try:
    with request(method, path, body and json.dumps(body).encode(), timeout) as r: return url, json.load(r)
  except urllib.error.HTTPError as e:
    try: msg = json.load(e)['error']
    except (ValueError, KeyError): msg = f'{e.code} {e.reason}'
    sys.exit('jmpdsk: ' + msg)
  except urllib.error.URLError as e: sys.exit(f'jmpdsk: no server at {url} ({e.reason})')


def post(path, data):
  'Prints nothing and never fails: a hook must not get in the way.'
  try: request('POST', path, data, 1).close()
  except Exception: pass


def hook():
  'Claude Code command hook: posts the event on stdin; a PermissionRequest waits for the owner.'
  if os.environ.get('JMPDSK_PROBE'): return  # jmpdsk asking the CLI for its commands: no session
  data = sys.stdin.buffer.read()
  if b'"PermissionRequest"' in data and json.loads(data).get('hook_event_name') == 'PermissionRequest':
    return approval(data)
  post('/_hook', data)


def approval(data):
  '''Ask the owner in the app and print the decision.  Unreachable, not
  listed, gone or timed out: print nothing, and Claude Code asks its own way.'''
  try:
    with request('POST', '/_approvals/ask', data, 5) as r: aid = json.load(r).get('id')
    while aid:
      with request('GET', '/_approvals/wait?' + urlencode(dict(id = aid)), timeout = 60) as r:
        d = json.load(r).get('decision')
      if d: return print(json.dumps(dict(hookSpecificOutput = dict(hookEventName = 'PermissionRequest',
        decision = d))), flush = True)
  except Exception: pass


def status(name, line):
  'A status line on the agents page.'
  post('/_status', urlencode(dict(name = name, line = line)).encode())


def statusline():
  '''Claude Code statusLine command: prints a short line and posts the status
  JSON (plan usage, context window) for the agents page.'''
  data = sys.stdin.buffer.read()
  try:
    d = json.loads(data)
    c, r = d.get('context_window') or {}, d.get('rate_limits') or {}
    out = [(d.get('model') or {}).get('display_name', '')]
    if c.get('used_percentage') is not None: out.append('ctx %d%%' % c['used_percentage'])
    for k, n in ('five_hour', '5h'), ('seven_day', '7d'):
      if (r.get(k) or {}).get('used_percentage') is not None: out.append('%s %d%%' % (n, r[k]['used_percentage']))
    print(' · '.join(x for x in out if x), flush = True)
  except (ValueError, AttributeError, TypeError): pass
  post('/_statusline', data)


def remote(method, name, q):
  'A remote action; its JSON answer.  Exits on errors.'
  a = call(method, '/_remote/' + name + ('?' + urlencode(q) if method == 'GET' else ''),
    q if method == 'POST' else None, 60)[1]
  if a.get('error'): sys.exit('jmpdsk: ' + a['error'])
  return a


def poll(name, q, until):
  'GET a long-poll remote action until until(answer).'
  while True:
    a = remote('GET', name, q)
    if until(a): return a


def cli(args):
  '''jmpdsk account list; jmpdsk session new|wait: sessions on other accounts,
  for agents.  Only when the owner asks.'''
  parent = os.environ.get('CLAUDE_CODE_SESSION_ID', '')
  p = argparse.ArgumentParser(prog = 'jmpdsk', description = 'Accounts and sessions of the running '
    'server.  Start sessions only when the owner asks.')
  sub = p.add_subparsers(dest = 'what', required = True)
  sub.add_parser('account').add_argument('cmd', choices = ['list'])
  s = sub.add_parser('session').add_subparsers(dest = 'cmd', required = True)
  n = s.add_parser('new', help = 'start a session; prints its id.  On another account than this '
    "session's, the owner approves it first")
  n.add_argument('prompt')
  n.add_argument('--account', help = "default: this session's, else the default")
  n.add_argument('--cwd', default = os.getcwd(), help = 'default: the current directory')
  n.add_argument('--model')
  n.add_argument('--effort')
  n.add_argument('--issue', help = "e.g. CO-12: the session goes in the issue's thread")
  s.add_parser('wait', help = 'wait for its turn to end; prints its last reply').add_argument('id')
  o = p.parse_args(args)

  if o.what == 'account':
    a = remote('GET', 'accounts', dict(parent = parent))
    for x in a['accounts']:
      print(x + ''.join(f' ({k})' for k in ('default', 'current') if a[k] == x))
  elif o.cmd == 'new':
    q = {k: v for k, v in dict(parent = parent, prompt = o.prompt, account = o.account, cwd = o.cwd,
      model = o.model, effort = o.effort).items() if v}
    issue = o.issue and '/_issues/' + quote(o.issue, safe = '@')
    if issue: call('GET', issue)  # it exists
    a = remote('POST', 'spawn', q)
    if 'ask' in a:
      print('waiting for the owner to approve', file = sys.stderr, flush = True)
      a = poll('spawned', dict(ask = a['ask']), bool)
    if issue: call('POST', issue + '/sessions', dict(id = a['id'], title = o.prompt.strip().split('\n')[0][:80]))
    print(a['id'])
  else:
    a = poll('wait', dict(id = o.id), lambda a: not a['running'])
    print(a['reply'])
    if a['error']: sys.exit('jmpdsk: ' + a['error'])
