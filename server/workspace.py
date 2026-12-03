'''The workspace: doc folders served at /<path>/, watched for changes.

A change to a served file sends its URLs to open pages, which reload when the
page or something it loaded changed.  The workspace file is watched too.'''
import html, json, os, re, time
from .core import ROOT, bump, cond, read_json

WIDGETS = os.path.join(ROOT, 'widgets')
APP = os.path.join(ROOT, 'app/dist')

INJECT = b'''<script>(() => {
  const k = 'docs-scroll:' + location.pathname
  const y = sessionStorage.getItem(k)
  if (y) addEventListener('load', () => scrollTo(0, +y))
  const q = document.querySelector('[data-agents]') ? '?agents' : ''
  const es = window.DOCS_EVENTS = new EventSource('/_events' + q)
  // Reload only when a changed file is this page or something it loaded
  es.onmessage = e => {
    const used = new Set([location.pathname, ...performance.getEntriesByType('resource')
      .map(r => new URL(r.name).pathname)])
    if (JSON.parse(e.data).some(p => used.has(p))) {
      sessionStorage.setItem(k, scrollY); location.reload()
    }
  }
})()</script>'''

path = None             # the workspace file
ws = {}                 # its contents
projects = progress = None
mounts = []             # [(url prefix, folder)], longest prefix first
changed_urls = '[]'     # last unnamed SSE event
workspace_json = '{}'   # last /_workspace body
titles = {}             # doc path -> (mtime, title)


def load():
  global ws, projects, progress, mounts
  d = read_json(path)
  root = os.path.realpath(os.path.expanduser(d.get('projects', '~/projects')))
  m = [('/' + p.strip('/') + '/', os.path.realpath(os.path.join(root, p)))
    for p in d.get('docs', [])]
  ws, projects, mounts = d, root, sorted(m, key = lambda x: -len(x[0]))
  progress = os.path.join(root, d['progress']) if d.get('progress') else None


def translate(url):
  'File for a URL path, or None.'
  if url == '/_/progress.json': return progress
  for prefix, root in [('/_/', WIDGETS)] + mounts + [('/', APP)]:
    if (url + '/').startswith(prefix):
      rel = os.path.normpath(url[len(prefix):]).lstrip('/')
      return None if rel.startswith('..') else os.path.join(root, rel)


def urls_of(p):
  'URLs a file is served at.'
  out = ['/_/progress.json'] if p == progress else []
  for prefix, root in mounts + [('/_/', WIDGETS)]:
    if p.startswith(root + '/'): out.append(prefix + os.path.relpath(p, root))
  return out


def walk(root):
  for d, dirs, files in os.walk(root):
    dirs[:] = [x for x in dirs if not x.startswith('.') and x != '__pycache__']
    for f in files: yield os.path.join(d, f)


DOCS = ('.html', '.md')


def title(p):
  # An HTML doc's <title>, a markdown doc's first heading, else its name
  t = os.path.getmtime(p)
  if titles.get(p, (None,))[0] != t:
    with open(p, 'rb') as f: head = f.read(16384)
    m = re.search(rb'^#\s+(.+)$', head, re.M) if p.endswith('.md') else \
      re.search(rb'<title>(.*?)</title>', head, re.S | re.I)
    titles[p] = t, html.unescape(m[1].decode(errors = 'replace').strip()) if m else \
      os.path.splitext(os.path.basename(p))[0]
  return titles[p][1]


def workspace():
  out = []
  for p in ws.get('docs', []):
    url, root = '/' + p.strip('/') + '/', os.path.realpath(os.path.join(projects, p))
    docs = []
    for f in walk(root):
      if not f.endswith(DOCS): continue
      try: docs.append(dict(url = url + os.path.relpath(f, root), title = title(f)))
      except OSError: pass
    out.append(dict(project = p.split('/')[0], path = p.strip('/'), url = url,
      docs = sorted(docs, key = lambda d: d['url'])))
  return dict(title = ws.get('title', ''), docs = out)


def docs():
  return sorted(d['url'] for f in workspace()['docs'] for d in f['docs'])


def snapshot():
  s = {}
  for p in [path, progress] + [f for r in [WIDGETS] + [r for _, r in mounts] for f in walk(r)]:
    try: s[p] = os.stat(p).st_mtime_ns
    except (OSError, TypeError): pass
  return s


def watch():
  global changed_urls, workspace_json
  workspace_json = json.dumps(workspace())
  last = snapshot()
  while True:
    time.sleep(0.5)
    now = snapshot()
    if now == last: continue
    paths = {p for p in now.keys() | last.keys() if now.get(p) != last.get(p)}
    if path in paths:
      load()
      now = snapshot()
    urls = sorted({u for p in paths for u in urls_of(p)})
    w = json.dumps(workspace()) if path in paths or any(p.endswith(DOCS) for p in paths) \
      else workspace_json
    last = now
    with cond:
      if urls:
        changed_urls = json.dumps(urls)
        bump('files')
      if w != workspace_json:
        workspace_json = w
        bump('workspace')
