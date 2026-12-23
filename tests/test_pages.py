'HTML pages are sandboxed: their key opens the web assets of their scope and nothing else'
import json, os, sys, tempfile, threading, unittest, urllib.error, urllib.request
from unittest import mock

tmp = tempfile.TemporaryDirectory()
os.environ['JMPDSK_CONFIG'] = os.path.join(tmp.name, 'config')  # before the import: auth.DIR
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from jmpdsk import artifacts, auth, issues, pages, workspace
from jmpdsk.handler import Handler, Server


class Pages(unittest.TestCase):
  def setUp(self):
    tmp = tempfile.TemporaryDirectory()
    self.addCleanup(tmp.cleanup)
    self.root = os.path.realpath(tmp.name)
    for p in ('a/docs/x.html', 'a/s.css', 'a/i.svg', 'a/main.py', 'a/.env.json', 'b/s.css', 'out/x.html', 'out/s.css',
        's.css', 'art/x.html', 'art/data.txt'):
      os.makedirs(os.path.dirname(os.path.join(self.root, p)), exist_ok = True)
      with open(os.path.join(self.root, p), 'w') as f: f.write('<!doctype html><p>x')
    os.symlink(self.root + '/b/s.css', self.root + '/a/link.css')
    for m in (mock.patch.object(auth, 'DIR', self.root + '/config'),
        mock.patch.object(workspace, 'roots', {k: f'{self.root}/{k}' for k in 'ab'}),
        mock.patch.dict(artifacts.items, {'art': dict(id = 'art', kind = 'dir', path = self.root + '/art')})):
      m.start()
      self.addCleanup(m.stop)
    server = Server(('127.0.0.1', 0), Handler)
    self.base = f'http://127.0.0.1:{server.server_address[1]}'
    threading.Thread(target = server.serve_forever, daemon = True).start()
    self.addCleanup(server.server_close)
    self.addCleanup(server.shutdown)

  def get(self, path, signed = False, **hs):
    class Stay(urllib.request.HTTPRedirectHandler):
      def redirect_request(self, *a): pass
    if signed: hs['Authorization'] = 'Bearer ' + auth.token()
    try:
      with urllib.request.build_opener(Stay).open(urllib.request.Request(self.base + path, headers = hs)) as r:
        return r.status, r.headers, r.read()
    except urllib.error.HTTPError as e:
      with e: return e.code, e.headers, e.read()

  def page(self, path):
    'The sandboxed URL of the page at path, up to its path.'
    code, hs, _ = self.get(path + '?page', True)
    self.assertEqual(code, 302)
    return hs['Location'].removesuffix(path + '?page')

  def test_own_url(self):
    'At its own URL a page has no scripts; in a browser tab the app shows it.'
    for p in '/a/docs/x.html', '/a/i.svg', f'/_f{self.root}/out/x.html', '/_a/art/x.html':
      self.assertEqual(self.get(p)[0], 401)
      self.assertEqual(self.get(p, True)[1]['Content-Security-Policy'], 'sandbox')
      code, hs, _ = self.get(p, True, **{'Sec-Fetch-Dest': 'document'})
      self.assertEqual((code, hs['Location'][:7]), (302, '/#view='))

  def test_scope(self):
    r, key = self.root, self.page('/a/docs/x.html')
    code, hs, body = self.get(key + '/a/docs/x.html')
    self.assertEqual((code, body), (200, b'<!doctype html>' + pages.SCRIPT + b'<p>x'))
    self.assertTrue(hs['Content-Security-Policy'].startswith(f'sandbox allow-scripts; default-src {self.base}{key}/a/ '))
    self.assertEqual(self.get(key + '/a/s.css')[0], 200)
    for p in '/a/main.py', '/a/.env.json', '/a/link.css', '/a/../b/s.css', '/b/s.css', f'/_f{r}/s.css', '/_a/art/x.html':
      self.assertEqual(self.get(key + p)[0], 404, p)
    key = self.page(f'/_f{r}/out/x.html')
    self.assertEqual([self.get(f'{key}/_f{r}/{p}')[0] for p in ('out/s.css', 's.css', 'a/s.css')], [200, 404, 404])
    key = self.page('/_a/art/x.html')
    self.assertEqual([self.get(key + p)[0] for p in ('/_a/art/data.txt', '/_a/art/', '/a/s.css')], [200, 200, 404])

  def test_key(self):
    'A key is no login, and a new token ends it.'
    key = self.page('/a/docs/x.html')
    for p in '/_agents', '/_/progress.json', '/a/s.css': self.assertEqual(self.get(p)[0], 401, p)
    self.assertEqual(self.get(key + '/_agents')[0], 404)
    auth.new_token()
    self.assertEqual(self.get(key + '/a/s.css')[0], 404)

  def test_progress(self):
    d = dict(projects = [dict(id = 'p', repo = 'a'), dict(id = 'q', repo = 'b')], decisions = {'/a/x.html': [], '/b/x.html': []})
    with mock.patch.object(issues, 'progress', lambda: d):
      own = json.loads(self.get(self.page('/a/docs/x.html') + '/a/?progress')[2])
      self.assertEqual(own, dict(projects = d['projects'][:1], decisions = {'/a/x.html': []}))
      self.assertEqual(json.loads(self.get(self.page('/_a/art/x.html') + '/_a/art/?progress')[2]), dict(projects = [], decisions = {}))


if __name__ == '__main__': unittest.main()
