'''HTML pages, sandboxed: a repo may be someone else's code.  A page runs in an
origin of its own, without the cookie, at /_p/<key>/<its path>.  The key, which
only the server can make, opens the web assets of the page's scope: its repo,
its artifact or, outside both, its folder.  The page's policy lets it load
those, the widgets and the sites the owner allowed it (settings.py), nothing
else.  widgets/page.js, put in each page, talks to the app.'''
import hashlib, hmac, os, re
from urllib.parse import quote
from . import artifacts, auth, files, issues, settings, workspace

ASSETS = set('html htm css js mjs map json wasm svg png jpg jpeg gif webp avif ico bmp woff woff2 ttf otf '
  'mp3 mp4 webm ogg wav vtt webmanifest'.split())
SCRIPT = b'<script src="/_/page.js"></script>'
DOCTYPE = re.compile(rb'\s*(<!--.*?-->\s*)*<!doctype[^>]*>', re.I | re.S)
SANDBOX = 'sandbox'  # policy of a file at its own URL: no scripts, no origin


def active(p): return files.kind(p).startswith(('text/html', 'image/svg'))  # it can run scripts


def place(path, n = None):
  '''(root, rel, n) of the file at URL path (unquoted) /<repo>/..., /_f/... or
  /_a/<id>/...: rel under folder root, which the first n parts of path name;
  None if no such root.  n: given, that of a key.'''
  s = path[1:].split('/')
  if s[0] == '_a':
    a = artifacts.items.get(s[1]) if len(s) > 2 else None
    if not a or a['kind'] == 'proxy': return
    rel, name = '/'.join(s[2:]), os.path.basename(a['path'])
    if a['kind'] == 'dir': return a['path'], rel, 2
    return (os.path.dirname(a['path']), name, 2) if rel in ('', name) else None
  if s[0] == files.OUTSIDE:
    n = n or len(s) - 1
    return '/' + '/'.join(s[1:n]), '/'.join(s[n:]), n
  root = workspace.roots.get(s[0])
  return root and (root, '/'.join(s[1:]), 1)


def scope(path, n): return '/'.join(path.split('/')[:n + 1]) + '/'
def key(scope, n): return f'{n}-' + hmac.new(auth.session().encode(), f'page:{scope}'.encode(), hashlib.sha256).hexdigest()
def url(path, n): return f'/_p/{key(scope(path, n), n)}{quote(path)}'


def opened(path):
  'The path and n of URL path (unquoted) /_p/<key>/<path>, or None if the key is not its.'
  m = re.match(r'/_p/((\d+)-\w+)(/.*)', path, re.S)
  if m and '..' not in m[3].split('/') and auth.valid(m[1], key(scope(m[3], int(m[2])), int(m[2]))):
    return m[3], int(m[2])


def readable(path, n):
  'A page may read path in its scope of n parts: a web asset, or anything not hidden in an artifact.'
  rel = path.split('/')[n + 1:]
  return not any(s.startswith('.') for s in rel) and (path.startswith('/_a/') or
    rel[-1] == '' or rel[-1].rpartition('.')[2].lower() in ASSETS)


def policy(path, n, origin):
  'The Content-Security-Policy of the page at path, on the server at origin.'
  own = quote(scope(path, n))
  return (f"sandbox allow-scripts; default-src {origin}/_p/{key(scope(path, n), n)}{own} {origin}/_/ data: blob: "
    "'unsafe-inline' 'unsafe-eval' " + ' '.join(settings.load()['sites'].get(path, [])) + "; form-action 'none'")


def body(b):
  'Page b with page.js before all else but its doctype.'
  m = DOCTYPE.match(b)
  i = m.end() if m else 0
  return b[:i] + SCRIPT + b[i:]


def item(path):
  "The app's item for path: what it shows at /#view=<item>."
  return 'artifact:' + path.split('/')[2] if path.startswith('/_a/') else 'file:' + path[1:]


def progress(root):
  '/_/progress.json with only the projects and decisions of the repo that root is in.'
  repo = next((k for k, r in workspace.roots.items() if (root + '/').startswith(r + '/')), None)
  d = issues.progress()
  return dict(d, projects = [p for p in d['projects'] if p.get('repo') == repo],
    decisions = {k: v for k, v in d.get('decisions', {}).items() if k.startswith(f'/{repo}/')})
