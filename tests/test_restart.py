'POST /_restart: answers, then sets core.restart for main() to stop the server with RESTART'
import json, os, sys, tempfile, threading, unittest, urllib.error, urllib.request

tmp = tempfile.TemporaryDirectory()
os.environ['JMPDSK_CONFIG'] = os.path.join(tmp.name, 'config')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from jmpdsk import auth, core
from jmpdsk.handler import Handler, Server


class Restart(unittest.TestCase):
  @classmethod
  def setUpClass(cls):
    cls.server = Server(('127.0.0.1', 0), Handler)
    threading.Thread(target = cls.server.serve_forever, daemon = True).start()

  @classmethod
  def tearDownClass(cls): cls.server.shutdown()

  def call(self, **headers):
    r = urllib.request.Request(f'http://127.0.0.1:{self.server.server_address[1]}/_restart', b'{}',
      headers or {'Authorization': 'Bearer ' + auth.token()})
    try:
      with urllib.request.urlopen(r) as f: return f.status, json.loads(f.read())
    except urllib.error.HTTPError as e: return e.code, None

  def test_restart(self):
    core.restart.clear()
    # A browser posts only from a page of this server
    cookie = f'jmpdsk-{self.server.server_address[1]}={auth.session()}'
    self.assertEqual(self.call(Cookie = cookie, Origin = 'https://evil.example')[0], 403)
    self.assertEqual(self.call(), (200, {}))
    self.assertFalse(core.restart.is_set())  # not before the answer is out
    self.assertTrue(core.restart.wait(2))
    self.assertEqual(core.RESTART, 75)  # the sbx template's serve starts it again on 75


if __name__ == '__main__': unittest.main()
