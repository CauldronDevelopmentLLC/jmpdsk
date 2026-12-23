'''The workspace: its file names the repos, folders beside it, each served at
/<repo>/<path> (handler.file) and each with its issues.

A change to the workspace file, a widget, an artifact or a repo file served
lately (files.py) sends its URLs to open pages, which reload when the page or
something it loaded changed.'''
import json, os, re, sys, time
from . import artifacts, files
from .core import ROOT, bump, cond, read_json, walk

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
folder = None           # its folder, where the repos are
repos = {}              # repo -> {prefix, sites}
roots = {}              # repo -> its folder, symlinks resolved
changed_urls = '[]'     # last unnamed SSE event
workspace_json = '{}'   # last /_workspace body


def initials(name): return ''.join(w[0] for w in re.split(r'[^A-Za-z0-9]+', name) if w).upper()


def parse(d):
  'The repos of workspace file contents d.  ValueError when two have one prefix.'
  rs, by = {}, {}
  for k, v in d.get('repos', {}).items():
    p = (v or {}).get('prefix') or initials(k)
    if p in by: raise ValueError(f'repos {by[p]} and {k} both have the prefix {p}; give one a "prefix"')
    by[p], rs[k] = k, dict(prefix = p, sites = (v or {}).get('sites', []))
  return rs


def load():
  'Read the workspace file.  ValueError when two repos have one prefix.'
  global ws, folder, repos, roots
  d = read_json(path)
  rs, folder = parse(d), os.path.dirname(path)
  ws, repos, roots = d, rs, {k: os.path.realpath(os.path.join(folder, k)) for k in rs}


def folders(): return sorted(f for f in os.listdir(folder) if f[0] != '.' and os.path.isdir(os.path.join(folder, f)))


def edit(f):
  'Rewrite the workspace file with f(its contents, its repos) -> (code, body); written on 200.  watch() loads it.'
  with cond:
    with open(path) as fp: d = json.load(fp)
    d.setdefault('repos', {})
    code, body = f(d, parse(d))
    if code == 200:
      with open(path + '.tmp', 'w') as fp: fp.write(json.dumps(d, indent = 2, ensure_ascii = False) + '\n')
      os.replace(path + '.tmp', path)
    return code, body


def put_repo(q, new):
  'Write repo q {name, prefix, sites} to the workspace file: a new one, else one listed.'
  name, p, sites = q['name'], q.get('prefix') or initials(q['name']), q.get('sites') or []
  if not (isinstance(name, str) and isinstance(sites, list) and all(isinstance(s, str) and s for s in sites)):
    raise ValueError('bad repo')
  def put(d, rs):
    taken = {v['prefix']: k for k, v in rs.items() if k != name}.get(p)
    if new and name in rs: return 409, dict(error = name + ' is a repo already')
    if not new and name not in rs: return 404, dict(error = 'no repo ' + name)
    if new and name not in folders(): return 404, dict(error = f'no folder {name} beside the workspace file')
    if not re.fullmatch(r'[A-Z][A-Z0-9]*', p): return 400, dict(error = 'prefix: capitals and digits, e.g. MP')
    if taken: return 409, dict(error = f'prefix {p} is taken by {taken}')
    e = {**(d['repos'].get(name) or {}), 'prefix': q.get('prefix'), 'sites': sites}
    d['repos'][name] = {k: v for k, v in e.items() if v}
    return 200, dict(name = name)
  return edit(put)


def add_repo(q):
  'POST /_workspace/repos/add {name, prefix, sites}: list a folder beside the workspace file as a repo.'
  return put_repo(q, True)


def edit_repo(q):
  'POST /_workspace/repos/edit {name, prefix, sites}: change a repo; its issues take a new prefix.'
  return put_repo(q, False)


def remove_repo(q):
  'POST /_workspace/repos/remove {name}: drop a repo from the workspace file; its folder and issues stay.'
  def remove(d, rs):
    if q['name'] not in d['repos']: return 404, dict(error = 'no repo ' + q['name'])
    del d['repos'][q['name']]
    return 200, dict(name = q['name'])
  return edit(remove)


def progress_changed():
  'The issues changed, so /_/progress.json did: send it as a changed file.  Hold cond.'
  global changed_urls
  changed_urls = '["/_/progress.json"]'
  bump('files')


def translate(url):
  'File for a URL path of the widgets (/_/) or the app, or None.'
  for prefix, root in ('/_/', WIDGETS), ('/', APP):
    if (url + '/').startswith(prefix):
      rel = os.path.normpath(url[len(prefix):]).lstrip('/')
      return None if rel.startswith('..') else os.path.join(root, rel)


def urls_of(p):
  'URLs a widget or artifact file is served at.'
  return ['/_/' + os.path.relpath(p, WIDGETS)] * p.startswith(WIDGETS + '/') + artifacts.urls_of(p)


def workspace():
  return dict(title = ws.get('title', ''), folder = folder, home = os.path.expanduser('~'),
    repos = [dict(key = k, **v) for k, v in repos.items()])


def snapshot():
  s = {}
  for p in [path, *walk(WIDGETS), *artifacts.files()]:
    try: s[p] = os.stat(p).st_mtime_ns
    except OSError: pass
  return s


def watch():
  global changed_urls, workspace_json
  workspace_json = json.dumps(workspace())
  last = snapshot()
  while True:
    time.sleep(0.5)
    now, seen = snapshot(), files.changed()
    if now == last and not seen: continue
    paths = {p for p in now.keys() | last.keys() if now.get(p) != last.get(p)}
    last = now
    if path in paths:
      try: load()
      except ValueError as e: print('jmpdsk: ' + str(e), file = sys.stderr)
    urls = sorted({u for p in paths for u in urls_of(p)} | set(seen))
    w = json.dumps(workspace())
    with cond:
      if urls:
        changed_urls = json.dumps(urls)
        bump('files')
      if w != workspace_json:
        workspace_json = w
        bump('workspace')
