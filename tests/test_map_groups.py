'Map: groups and collapsed folders saved in .jmpdsk/map.json, POST /_map/groups and /_map'
import json, os, sys, tempfile, threading, unittest, urllib.error, urllib.request

tmp = tempfile.TemporaryDirectory()
os.environ['JMPDSK_CONFIG'] = os.path.join(tmp.name, 'config')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from jmpdsk import auth, map, workspace
from jmpdsk.core import versions
from jmpdsk.handler import Handler, Server

G = dict(groups = [dict(dir = 'app/src', name = 'vendor', kids = ['boost', 'sqlite3.c'], hidden = True)],
  hidden = ['app/src/boost'])


class Groups(unittest.TestCase):
  @classmethod
  def setUpClass(cls):
    os.makedirs(os.path.join(tmp.name, 'app/src'))
    with open(os.path.join(tmp.name, 'app/src/a.py'), 'w') as f: f.write('a = 1\n')
    workspace.path = os.path.join(tmp.name, 'ws.jmpdsk')
    with open(workspace.path, 'w') as f: json.dump(dict(repos = {'app': {}}), f)
    workspace.load()
    cls.server = Server(('127.0.0.1', 0), Handler)
    threading.Thread(target = cls.server.serve_forever, daemon = True).start()

  @classmethod
  def tearDownClass(cls): cls.server.shutdown()

  def call(self, path, body = None, **headers):
    r = urllib.request.Request(f'http://127.0.0.1:{self.server.server_address[1]}{path}',
      None if body is None else json.dumps(body).encode(),
      headers or {'Authorization': 'Bearer ' + auth.token()})
    try:
      with urllib.request.urlopen(r) as f: return f.status, json.loads(f.read())
    except urllib.error.HTTPError as e: return e.code, None

  def test_round_trip(self):
    v, n = versions['map'], map.counts['groups']
    self.assertEqual(self.call('/_map/groups', G), (200, G))
    self.assertEqual((versions['map'], map.counts['groups']), (v + 1, n + 1))  # the map event, part "groups"
    with open(os.path.join(tmp.name, '.jmpdsk/map.json')) as f: self.assertEqual(json.load(f), G)
    self.assertEqual(self.call('/_map?part=groups'), (200, G))
    code, m = self.call('/_map')
    self.assertEqual((m['groups'], m['hidden'], [f['path'] for f in m['files']]), (G['groups'], G['hidden'],
      ['app/src/a.py']))

  def test_refused(self):
    for bad in [{}, dict(G, hidden = [1]), dict(G, groups = [dict(dir = 'a', name = ' ', kids = ['b'])]),
        dict(G, groups = [dict(dir = 'a', name = 'n', kids = [])]), dict(G, groups = [dict(name = 'n', kids = ['b'])])]:
      self.assertEqual(self.call('/_map/groups', bad)[0], 400, bad)
    # A browser posts only from a page of this server
    cookie = f'jmpdsk-{self.server.server_address[1]}={auth.session()}'
    self.assertEqual(self.call('/_map/groups', G, Cookie = cookie, Origin = 'https://evil.example')[0], 403)


if __name__ == '__main__': unittest.main()
