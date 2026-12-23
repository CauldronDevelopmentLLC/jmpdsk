'Repos: listings, files at /<repo>/<path>, saving them, refused paths, prefixes; the client finds the server; /_cert'
import json, os, subprocess, sys, tempfile, threading, unittest, unittest.mock, urllib.error, urllib.request

tmp = tempfile.TemporaryDirectory()
os.environ['JMPDSK_CONFIG'] = os.path.join(tmp.name, 'config')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from jmpdsk import auth, client, files, workspace
from jmpdsk.handler import Handler, Server


def put(path, text = 'x'):
  os.makedirs(os.path.dirname(path), exist_ok = True)
  with open(path, 'w') as f: f.write(text)


class Files(unittest.TestCase):
  @classmethod
  def setUpClass(cls):
    root = os.path.realpath(tmp.name)
    repo = os.path.join(root, 'repo')
    for p, t in [('a.py', 'print(1)\n'), ('docs/x.html', '<p>x'), ('docs/plan.html', '<p>plan'), ('build/out.txt', ''),
        ('.gitignore', 'build/\n*.log\n'), ('new.log', ''), ('new.txt', '')]:
      put(os.path.join(repo, p), t)
    put(os.path.join(root, 'secret.txt'))
    put(os.path.join(root, 'plain/node_modules/m.js'))
    put(os.path.join(root, 'plain/b.c'))
    os.symlink(os.path.join(root, 'secret.txt'), os.path.join(repo, 'link.txt'))
    git = lambda *a: subprocess.run(['git', '-C', repo, *a], check = True, capture_output = True)
    git('init', '-q')
    git('add', 'a.py', 'docs', '.gitignore')
    workspace.path = os.path.join(root, 'ws.jmpdsk')
    with open(workspace.path, 'w') as f: json.dump(dict(repos = {'repo': {'prefix': 'R'}, 'plain': None}), f)
    workspace.load()
    files.cache.clear()
    cls.server = Server(('127.0.0.1', 0), Handler)
    threading.Thread(target = cls.server.serve_forever, daemon = True).start()

  @classmethod
  def tearDownClass(cls): cls.server.shutdown()

  def get(self, path, data = None, method = None, **hs):
    r = urllib.request.Request(f'http://127.0.0.1:{self.server.server_address[1]}{path}', data,
      {'Authorization': 'Bearer ' + auth.token(), **hs}, method = method)
    try:
      with urllib.request.urlopen(r) as f: return f.status, f.headers, f.read()
    except urllib.error.HTTPError as e: return e.code, e.headers, e.read()

  def put(self, path, data, **hs):
    code, _, body = self.get(path, data, 'PUT', **hs)
    return code, json.loads(body) if code in (200, 409) else None

  def listing(self, q): return json.loads(self.get('/_files?' + q)[2])

  def test_repos(self):
    self.assertEqual(workspace.workspace()['repos'], [dict(key = 'repo', prefix = 'R', sites = []),
      dict(key = 'plain', prefix = 'P', sites = [])])
    self.assertEqual(workspace.repos['plain'], dict(prefix = 'P', sites = []))
    self.assertEqual(workspace.initials('camotics-online'), 'CO')
    old = workspace.path
    workspace.path = os.path.join(tmp.name, 'clash.jmpdsk')
    with open(workspace.path, 'w') as f: json.dump(dict(repos = {'plain': {}, 'pp': {'prefix': 'P'}}), f)
    try: self.assertRaisesRegex(ValueError, 'plain and pp', workspace.load)
    finally:
      workspace.path = old
      workspace.load()

  def test_listing(self):
    self.assertEqual(self.listing('repo=repo'), dict(repo = 'repo', all = False, truncated = False,
      files = ['.gitignore', 'a.py', 'docs/plan.html', 'docs/x.html', 'link.txt', 'new.txt']))
    every = self.listing('repo=repo&all=1')['files']
    self.assertIn('build/out.txt', every)
    self.assertIn('new.log', every)
    self.assertFalse([f for f in every if f.startswith('.git/')])
    self.assertEqual(self.listing('repo=plain')['files'], ['b.c'])  # not git: walked
    self.assertEqual(self.get('/_files?repo=nope')[0], 404)

  def test_stats(self):
    st = self.listing('repo=repo&dir=.')['stats']
    self.assertEqual(st['a.py'][0], 1)
    self.assertNotIn('link.txt', st)  # outside the repo
    self.assertEqual(sorted(self.listing('repo=repo&dir=docs')['stats']), ['plan.html', 'x.html'])
    for d in ['..', '.git', 'nope']: self.assertEqual(self.get('/_files?repo=repo&dir=' + d)[0], 404, d)

  def test_file(self):
    code, hs, body = self.get('/repo/a.py')
    self.assertEqual((code, hs['Content-Type'], body), (200, 'text/plain; charset=utf-8', b'print(1)\n'))
    code, hs, body = self.get('/repo/a.py?head=5')
    self.assertEqual((body, hs['X-File-Size']), (b'print', '9'))
    self.assertEqual(self.get('/repo/build/out.txt')[0], 200)  # ignored, still served
    # A page gets the live-reload script, unless ?noreload; its source with ?head
    code, hs, body = self.get('/repo/docs/x.html')
    self.assertEqual((hs['Content-Type'], body), ('text/html; charset=utf-8', b'<p>x' + workspace.INJECT))
    self.assertEqual(self.get('/repo/docs/x.html?noreload')[2], b'<p>x')
    self.assertEqual(self.get('/repo/docs/x.html?head=100')[2], b'<p>x')
    # A folder: its plan.html, at the folder's URL (redirected to /repo/docs/)
    self.assertEqual(self.get('/repo/docs')[2], b'<p>plan' + workspace.INJECT)

  def test_save(self):
    # PUT replaces an existing file, its mode kept; If-Match must be its version
    p = os.path.join(workspace.folder, 'repo/save.sh')
    link = os.path.join(workspace.folder, 'repo/save-link.sh')
    def clean():
      for f in (p, link): os.remove(f)
      files.changed()  # forget them
    self.addCleanup(clean)
    put(p, 'a')
    os.chmod(p, 0o750)
    v = self.get('/repo/save.sh')[1]['X-File-Version']
    self.assertEqual(v, files.stamp(p))
    self.assertTrue(self.get('/repo/docs/x.html')[1]['X-File-Version'])
    code, body = self.put('/repo/save.sh', b'b', **{'If-Match': v})
    self.assertEqual((code, body['version']), (200, files.stamp(p)))
    self.assertEqual((open(p).read(), os.stat(p).st_mode & 0o777), ('b', 0o750))
    self.assertEqual(self.put('/repo/save.sh', b'c', **{'If-Match': v}),
      (409, dict(error = 'Changed on disk', version = body['version'])))
    self.assertEqual(self.put('/repo/save.sh', b'c')[0], 200)  # no If-Match: overwrite
    self.assertEqual(open(p).read(), 'c')
    self.assertEqual(sorted(os.listdir(os.path.dirname(p))).count('save.sh'), 1)
    self.assertFalse([n for n in os.listdir(os.path.dirname(p)) if n.startswith('.save.sh.')])  # no temp left
    # A symlink inside the repo is written through to its target
    os.symlink('save.sh', link)
    self.assertEqual(self.put('/repo/save-link.sh', b'd')[0], 200)
    self.assertEqual((open(p).read(), os.path.islink(link)), ('d', True))
    # No new files, nothing outside the repo or in .git; a browser only from a page of this server
    for path in ['/repo/nope.txt', '/repo/docs', '/repo/link.txt', '/repo/.git/HEAD', '/nope/a.py']:
      self.assertEqual(self.put(path, b'x')[0], 404, path)
    with open(os.path.join(workspace.folder, 'secret.txt')) as f: self.assertEqual(f.read(), 'x')
    cookie = f'jmpdsk-{self.server.server_address[1]}={auth.session()}'
    self.assertEqual(self.put('/repo/save.sh', b'e', Authorization = '', Cookie = cookie)[0], 403)

  def test_outside(self):
    # /_f/<absolute path>: any file, sandboxed so a page's scripts can't reach jmpdsk
    p = os.path.join(workspace.folder, 'out side/p.html')
    put(p, '<p>x')
    self.addCleanup(files.viewed.pop, p, None)
    url = '/_f' + p.replace(' ', '%20')
    code, hs, body = self.get(url)
    self.assertEqual((code, hs['Content-Security-Policy'], body), (200, 'sandbox allow-scripts', b'<p>x'))
    self.assertIsNone(self.get('/repo/docs/x.html')[1]['Content-Security-Policy'])
    self.assertEqual(self.put(url, b'y')[0], 200)
    with open(p) as f: self.assertEqual(f.read(), 'y')
    self.assertEqual(self.get('/_f/nope/a.txt')[0], 404)
    # Typed paths complete, from the workspace's folder unless absolute; a repo's file has its repo URL
    find = lambda t: json.loads(self.get('/_files/complete?path=' + t.replace(' ', '%20'))[2])
    here = workspace.folder + '/'
    top = os.path.dirname(workspace.folder) + '/'  # the folders above, normalized
    self.assertEqual(find('OUT'), dict(url = None, names = ['out side/'], up = top))
    self.assertEqual(find(p), dict(url = url, names = ['p.html'], up = here))
    self.assertEqual(find('repo/a.py'), dict(url = '/repo/a.py', names = ['a.py'], up = here))
    self.assertEqual(find('repo/n'), dict(url = None, names = ['new.log', 'new.txt'], up = here))
    self.assertEqual(find('nope/x'), dict(url = None, names = [], up = here))
    self.assertEqual(find('repo/../')['up'], top)
    self.assertIsNone(find('/')['up'])

  def test_refused(self):
    for p in ['/repo/../secret.txt', '/repo/%2E%2E/secret.txt', '/repo/link.txt', '/repo/.git/HEAD',
        '/repo/build/', '/nope/a.py', '/_files/repo/a.py']:
      self.assertEqual(self.get(p)[0], 404, p)

  def test_changed(self):
    self.get('/repo/new.txt')
    self.assertEqual(files.changed(), [])
    os.utime(os.path.join(workspace.folder, 'repo/new.txt'), ns = (1, 1))
    self.assertEqual(files.changed(), ['/repo/new.txt'])

  def test_cert(self):
    # Public, unlike everything else
    put(os.path.join(tmp.name, 'cert.pem'), 'PEM')
    self.server.cert = os.path.join(tmp.name, 'cert.pem')
    url = f'http://127.0.0.1:{self.server.server_address[1]}'
    with urllib.request.urlopen(url + '/_cert') as f:
      self.assertEqual((f.read(), f.headers['Content-Disposition']),
        (b'PEM', f'attachment; filename="jmpdsk-{self.server.server_address[1]}.crt"'))
    with self.assertRaises(urllib.error.HTTPError) as e: urllib.request.urlopen(url + '/_workspace')
    self.assertEqual(e.exception.code, 401)

  def test_login(self):
    # ?token= sets the cookie and moves, by a page of its own, to the URL
    # without the token, on this server only
    url = f'http://127.0.0.1:{self.server.server_address[1]}'
    with urllib.request.urlopen(f'{url}//other.host/x?token={auth.token()}&a=1') as f:
      self.assertEqual(f.read(), b'<meta http-equiv=refresh content="0; url=/other.host/x?a=1">')
      cookie = f.headers['Set-Cookie'].split(';')[0]
    with urllib.request.urlopen(urllib.request.Request(url + '/_workspace', headers = {'Cookie': cookie})) as f:
      self.assertEqual(f.status, 200)

  def test_client(self):
    # $JMPDSK_URL, else the url file the last server wrote, else the default
    with unittest.mock.patch.dict(os.environ, JMPDSK_URL = 'http://a'): self.assertEqual(client.base(), 'http://a')
    with unittest.mock.patch.dict(os.environ, JMPDSK_URL = ''):
      self.assertEqual(client.base(), 'https://localhost:8253')
      auth.write('url', 'http://b')
      self.assertEqual(client.base(), 'http://b')
