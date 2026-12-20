'''Terminals (JD-56): output from an offset on /_events, the list, resize, exit code, restart in the last folder,
rename, close.  Every one saved and started again with jmpdsk with its id; configured ones (JD-72) with their
folder and command.'''
import base64, json, os, sys, tempfile, threading, time, unittest, urllib.error, urllib.request

tmp = tempfile.TemporaryDirectory()
os.environ['JMPDSK_CONFIG'] = os.path.join(tmp.name, 'config')
os.environ['SHELL'] = '/bin/sh'
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from jmpdsk import auth, issues, terminals, workspace
from jmpdsk.core import read_json
from jmpdsk.handler import Handler, Server


class Terminals(unittest.TestCase):
  @classmethod
  def setUpClass(cls):
    root = os.path.realpath(tmp.name)
    os.makedirs(os.path.join(root, 'sub'))
    workspace.path = os.path.join(root, 'ws.json')
    with open(workspace.path, 'w') as f: json.dump({}, f)
    workspace.load()
    cls.server = Server(('127.0.0.1', 0), Handler)
    threading.Thread(target = cls.server.serve_forever, daemon = True).start()

  @classmethod
  def tearDownClass(cls):
    for i in list(terminals.terms): terminals.close(dict(id = i))
    cls.server.shutdown()

  def req(self, path, body = None):
    r = urllib.request.Request(f'http://127.0.0.1:{self.server.server_address[1]}{path}',
      json.dumps(body).encode() if body is not None else None, {'Authorization': 'Bearer ' + auth.token()})
    try: return urllib.request.urlopen(r, timeout = 10)
    except urllib.error.HTTPError as e: return e

  def post(self, action, **q):
    r = self.req('/_remote/terminal/' + action, q)
    return r.status, json.loads(r.read())

  def list(self): return json.loads(self.req('/_remote/terminal/list').read())

  def events(self, tid, at, until):
    'Events of terminal tid from offset at, until until(output so far, event) is true: output, last event.'
    out, sid = b'', f'{tid}-{at}'
    with self.req('/_events?stream=' + sid) as r:
      self.assertEqual(self.post('watch', stream = sid, id = tid, at = at), (200, {}))
      for line in r:
        if not line.startswith(b'data: '): continue
        e = json.loads(line[6:])
        if 'data' in e:
          self.assertEqual(e['at'], at + len(out))  # no gap, no repeat
          out += base64.b64decode(e['data'])
        if until(out, e): return out, e

  def test_terminal(self):
    code, r = self.post('new', cols = 80, rows = 24)
    tid = r['id']
    t = terminals.terms[tid]
    self.post('write', id = tid, data = 'cd sub; printf "\\033]0;T%s\\007" $((6*7)); echo hi-$((6*7))\n')
    out, _ = self.events(tid, 0, lambda o, e: b'hi-42' in o)
    l = self.list()
    self.assertEqual([(x['id'], x['name'], x['title'], os.path.basename(x['cwd']), x['exit']) for x in l],
      [(tid, '', 'T42', 'sub', None)])
    self.assertEqual(self.post('rename', id = tid, name = ' build box '), (200, {}))
    self.assertEqual((self.list()[0]['name'], self.list()[0]['title']), ('build box', 'T42'))
    self.post('resize', id = tid, cols = 100, rows = 30)
    self.post('write', id = tid, data = 'stty size\n')
    more, _ = self.events(tid, len(out), lambda o, e: b'30 100' in o)
    self.post('write', id = tid, data = 'exit 3\n')
    _, e = self.events(tid, len(out) + len(more), lambda o, e: e.get('exit') is not None)
    self.assertEqual(e['exit'], 3)
    self.assertEqual(self.post('write', id = tid, data = 'x')[0], 409)
    at = t.total
    self.assertEqual(self.post('restart', id = tid), (200, {}))
    self.post('write', id = tid, data = 'pwd\n')
    self.events(tid, at, lambda o, e: b'/sub\r\n' in o)
    self.assertEqual(self.list()[0]['name'], 'build box')  # kept by restart
    self.post('rename', id = tid, name = '')
    self.assertEqual(self.list()[0]['name'], '')
    self.assertEqual(self.post('rename', id = 'nope', name = 'x')[0], 404)
    pid = t.proc.pid
    self.post('close', id = tid)
    self.assertEqual(self.events(tid, 0, lambda o, e: 'gone' in e)[1], dict(id = tid, gone = True))
    for _ in range(50):
      if t.proc.poll() is not None: break
      time.sleep(.05)
    self.assertFalse(os.path.exists(f'/proc/{pid}'))

  def test_configured(self):
    tid = self.post('new')[1]['id']
    self.assertEqual(self.post('configure', id = tid, cwd = 'nope', cmd = 'x')[0], 400)
    self.assertEqual(self.post('configure', id = tid, name = ' dev ', cwd = 'sub', cmd = 'echo ran-$((6*7))'), (200, {}))
    saved = lambda: read_json(os.path.join(issues.folder(), 'terminals.json'))
    sub = os.path.join(workspace.folder, 'sub')
    self.assertEqual(saved(), {tid: dict(name = 'dev', cwd = sub, cmd = 'echo ran-$((6*7))')})
    self.assertEqual([x['conf'] for x in self.list()], [dict(cwd = sub, cmd = 'echo ran-$((6*7))')])
    old = terminals.terms.pop(tid)  # jmpdsk restarts
    old.hangup()
    terminals.resume()
    t = terminals.terms[tid]
    self.assertEqual((t.name, t.started != old.started), ('dev', True))
    out, _ = self.events(tid, 0, lambda o, e: b'ran-42\r\n' in o)
    self.post('write', id = tid, data = 'cd ..; pwd; exit\n')
    self.events(tid, len(out), lambda o, e: e.get('exit') is not None)
    at = t.total
    self.assertEqual(self.post('restart', id = tid), (200, {}))  # in its folder, the command again
    self.post('write', id = tid, data = 'pwd\n')
    self.events(tid, at, lambda o, e: b'ran-42\r\n' in o and b'/sub\r\n' in o)
    sid = 'old-run'
    with self.req('/_events?stream=' + sid) as r:  # another run's output: this one's from 0
      self.post('watch', stream = sid, id = tid, at = 10 ** 6, started = old.started)
      self.assertEqual(json.loads(next(l for l in r if l.startswith(b'data: '))[6:]),
        dict(id = tid, exit = None, started = t.started))
      self.assertEqual(json.loads(next(l for l in r if l.startswith(b'data: '))[6:])['at'], 0)
    self.assertEqual(self.post('configure', id = tid), (200, {}))  # cleared
    self.assertEqual((saved(), self.list()[0]['conf'], self.list()[0]['name']), ({tid: dict(name = 'dev')}, None, 'dev'))
    terminals.terms.pop(tid).hangup()  # unconfigured: back in the workspace folder
    terminals.resume()
    self.assertEqual((terminals.terms[tid].conf, terminals.terms[tid].cwd), (None, workspace.folder))
    self.post('configure', id = tid, cwd = '', cmd = '')
    self.assertEqual(list(saved()), [tid])
    self.post('close', id = tid)
    self.assertEqual(saved(), {})


if __name__ == '__main__': unittest.main()
