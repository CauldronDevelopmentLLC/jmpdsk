'''Terminals: the user's shell ($SHELL, else /bin/bash) in a
pseudo-terminal, started in the workspace folder.  Output is counted in bytes;
an /_events stream (see handler.events) carries it from the offset a
watch asked for, the last RING bytes kept for catching up.  Closing hangs up the shell's process group (SIGKILL after
GRACE).  When jmpdsk exits the masters close and the shells get SIGHUP.  A
restart runs a new shell in the last one's directory.  The list (names the
user gives, titles from OSC 0/2, folders, states) goes out as "terminals" on
/_events.  Every terminal is saved in .jmpdsk/terminals.json beside the
workspace file, {id: {name}}, a configured one {id: {name, cwd, cmd}}, and
started again on each jmpdsk start (resume).  A configured terminal's shells
start in cwd with cmd typed in, if cwd is there.  See API.md, "Terminals".'''
import base64, fcntl, json, os, re, secrets, select, signal, struct, subprocess, termios, threading, time
from . import issues, workspace
from .core import bump, cond, read_json

RING = 4 << 20   # bytes kept per terminal
BATCH = 256 << 10  # most bytes per event
GRACE = 2
TITLE = re.compile(rb'\x1b\][02];([^\x07\x1b]*)(?:\x07|\x1b\\)')
terms = {}
watches = {}  # /_events stream id -> {terminal id: [sent offset, state version]}


def listing():
  with cond: return [dict(id = t.id, name = t.name, title = t.title, cwd = t.cwd, exit = t.exit, started = t.started,
    conf = t.conf)
    for t in sorted(terms.values(), key = lambda t: t.started)]


def size(fd, cols, rows): fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack('HHHH', rows, cols, 0, 0))


class Term:
  def __init__(self, cols, rows, id = None, name = '', conf = None):
    self.id, self.cwd, self.buf, self.total, self.v = id or secrets.token_hex(6), workspace.folder, bytearray(), 0, 0
    self.lock, self.exit = threading.Lock(), None  # lock: fd, which the reader closes
    self.name, self.title, self.started = name, '', time.time()  # started: this run's output, see watch
    self.conf = conf  # configured: {cwd, cmd}
    self.start(cols, rows)

  def start(self, cols, rows):
    '''A new shell in cwd, a configured one's in its folder with its command
    typed in, read by its own thread.  If cwd is gone: in the workspace
    folder, without the command.'''
    if self.conf: self.cwd = self.conf['cwd']
    m, s = os.openpty()
    size(m, cols, rows)
    env = dict(os.environ, TERM = 'xterm-256color', COLORTERM = 'truecolor')
    spawn = lambda cwd: subprocess.Popen([os.environ.get('SHELL') or '/bin/bash'], stdin = s, stdout = s,
      stderr = s, cwd = cwd, env = env, start_new_session = True,
      preexec_fn = lambda: fcntl.ioctl(0, termios.TIOCSCTTY, 0))  # job control needs a terminal
    cmd = self.conf and self.conf['cmd']
    try:
      try: self.proc = spawn(self.cwd)
      except FileNotFoundError: self.proc, cmd = spawn(workspace.folder), None
    except OSError:
      os.close(m)
      raise
    finally: os.close(s)
    self.fd = m
    if cmd: os.write(m, (cmd + '\n').encode())
    threading.Thread(target = self.pump, args = (m, self.proc), daemon = True).start()

  def pump(self, fd, proc):
    'Read until every slave closes, or the shell has exited and output stops.'
    cwd = f'/proc/{proc.pid}/cwd'
    while True:
      try: d = os.read(fd, 65536) if select.select([fd], [], [], 1)[0] else None
      except OSError: d = b''  # EIO: no slave left
      if d:
        was = self.cwd, self.title
        try: self.cwd = os.readlink(cwd)  # Linux; elsewhere the start one
        except OSError: pass
        m = TITLE.findall(d)  # one split across reads is missed
        if m: self.title = m[-1].decode(errors = 'replace')
        with cond:
          if (self.cwd, self.title) != was: bump('terminals')
          self.buf += d
          del self.buf[:-RING]
          self.total += len(d)
          cond.notify_all()
      elif d == b'' or proc.poll() is not None: break
    code = proc.wait()
    with self.lock:
      os.close(fd)
      self.fd = None
    with cond:
      self.exit = 128 - code if code < 0 else code  # a signal as shells report it
      self.v += 1
      bump('terminals')

  def hangup(self):
    p = self.proc
    def kill(sig):
      if p.poll() is None:
        try: os.killpg(p.pid, sig)
        except OSError: pass
    kill(signal.SIGHUP)
    threading.Timer(GRACE, kill, (signal.SIGKILL,)).start()


def path(): return os.path.join(issues.folder(), 'terminals.json')


def save():
  'Write the terminals.  Hold cond.'
  d = {t.id: dict(name = t.name, **t.conf or {}) for t in sorted(terms.values(), key = lambda t: t.started)}
  os.makedirs(issues.folder(), exist_ok = True)
  with open(path() + '.tmp', 'w') as f: json.dump(d, f, indent = 1)
  os.replace(path() + '.tmp', path())


def resume():
  'Start the saved terminals, with their ids: their tabs reconnect.'
  for i, c in read_json(path()).items():
    t = Term(80, 24, i, c.get('name', ''), 'cwd' in c and dict(cwd = c['cwd'], cmd = c.get('cmd', '')) or None)
    with cond: terms[i] = t


def find(q):
  with cond: return terms.get(q['id'])


def new(q):
  t = Term(int(q.get('cols', 80)), int(q.get('rows', 24)))
  with cond:
    terms[t.id] = t
    save()
    bump('terminals')
  return 200, dict(id = t.id)


def write(q):
  t, d = find(q), q['data'].encode('latin-1' if q.get('binary') else 'utf-8')
  if not t: return 404, dict(error = 'No such terminal')
  with t.lock:
    if t.fd is None: return 409, dict(error = 'Not running')
    while d: d = d[os.write(t.fd, d):]
  return 200, {}


def resize(q):
  t = find(q)
  if t:
    with t.lock:
      if t.fd is not None: size(t.fd, int(q['cols']), int(q['rows']))
  return 200, {}


def restart(q):
  t = find(q)
  if not t: return 404, dict(error = 'No such terminal')
  with cond:
    if t.exit is None: return 409, dict(error = 'Still running')
    code, t.exit = t.exit, None  # taken: one restart at a time
  try: t.start(int(q.get('cols', 80)), int(q.get('rows', 24)))
  except OSError:
    with cond: t.exit = code
    raise
  with cond:
    t.v += 1
    bump('terminals')
  return 200, {}


def rename(q):
  "Name it; an empty name goes back to the shell's title."
  t = find(q)
  if not t: return 404, dict(error = 'No such terminal')
  with cond:
    t.name = q.get('name', '').strip()
    save()
    bump('terminals')
  return 200, {}


def configure(q):
  '''Name it and save it to start in folder cwd (from the workspace folder)
  with command cmd; without cwd, not saved any more.'''
  t, cwd = find(q), q.get('cwd')
  if not t: return 404, dict(error = 'No such terminal')
  if cwd is not None:
    cwd = os.path.normpath(os.path.join(workspace.folder, os.path.expanduser(cwd.strip())))
    if not os.path.isdir(cwd): return 400, dict(error = 'No such folder: ' + cwd)
  with cond:
    if cwd is None: t.conf = None
    else: t.name, t.conf = q.get('name', '').strip(), dict(cwd = cwd, cmd = q.get('cmd', '').strip())
    save()
    bump('terminals')
  return 200, {}


def close(q):
  with cond:
    t = terms.pop(q['id'], None)
    if t: save()
    bump('terminals')
  if t: t.hangup()
  return 200, {}


def watch(q):
  '''Follow terminal id on /_events stream from offset at, from 0 when the
  output there is of another run (started); without at, stop.'''
  with cond:
    w, t = watches.get(q['stream']), terms.get(q['id'])
    if w is None: return 404, dict(error = 'No such stream')
    if q.get('at') is None: w.pop(q['id'], None)
    else: w[q['id']] = [0 if t and q.get('started') not in (None, t.started) else int(q['at']), -1]
    cond.notify_all()
  return 200, {}


POST = {'terminal/' + f.__name__: f for f in (new, write, resize, restart, rename, configure, close,
  watch)}


def news(w):
  'The watched terminals with something to send.  Hold cond.'
  return [i for i, s in w.items() if s[1] is not None and
    (i not in terms or terms[i].v != s[1] or terms[i].total > s[0])]


def output(w):
  '''"terminal" events for watch w: each terminal's state first and when it
  changes, then its output from the offset, BATCH bytes at most.  Hold cond.'''
  def event(d): return b'event: terminal\ndata: ' + json.dumps(d).encode() + b'\n\n'
  msg = b''
  for i in news(w):
    t, s = terms.get(i), w[i]
    if not t:
      s[1] = None  # gone: said once
      msg += event(dict(id = i, gone = True))
      continue
    if t.v != s[1]:
      s[1] = t.v
      msg += event(dict(id = i, exit = t.exit, started = t.started))
    start = t.total - len(t.buf)
    at = min(max(s[0], start), t.total)  # behind the ring: skip ahead
    d = bytes(t.buf[at - start:at - start + BATCH])
    if d: msg += event(dict(id = i, at = at, data = base64.b64encode(d).decode()))
    s[0] = at + len(d)
  return msg
