'''Issues, docs and agents linked to files.  Text names a file by its
workspace path ("repo/path", "/repo/path", "repo/path:10-20"), or by a path
relative to its repo or, in a doc, to the doc's folder.'''
import os, re, time
from .. import issues as store, workspace
from ..core import DAY, cond
from .scan import cached

PATH = re.compile(r'(?<![\w.~@+\[\]-])[\w.~@+\[\]-]*(?:/[\w.~@+\[\]-]+)+')
DOCS = '.html', '.htm', '.md'
MAX = 1 << 20  # characters of a doc read
seen = {}  # session id -> (session, {path: {read, edit}}): files its agents read and edited, since start
touches = 0  # count of records in seen, so the map knows it changed
cache = {}  # doc's absolute path: (size, mtime, paths it names)


def refs(text):
  'The paths text names, as written.'
  return {m.rstrip('.') for m in PATH.findall(text)}


def named(names, paths, repo, folder = None):
  'The files in paths that names (refs of a text) are, in repo and, for a doc, its folder.'
  out = set()
  for p in names:
    c = next((c for c in (p.lstrip('/'), repo + '/' + p, folder and os.path.normpath(folder + '/' + p))
      if c in paths), None)
    if c: out.add(c)
  return out


def anchored(a, paths, repo, vue):
  '''The file of a page anchor in repo: its file (a path ending in one in the
  repo), else the innermost component found in vue {name: [paths]}.'''
  parts = (a.get('file') or '').strip('/').split('/')
  f = next((c for k in range(len(parts)) for c in [repo + '/' + '/'.join(parts[k:])] if c in paths), None)
  if f: return {f}
  return next((set(vue[c]) for c in a.get('components') or [] if c in vue), set())


def issues(paths):
  '''Open issues that name files in paths (refs, page anchors' file and
  components, paths in bodies and comments): [{id, title, status, files}].'''
  with store.lock:
    store.connect()
    rows = store.db.execute(store.ISSUE + " WHERE i.state = 'open' ORDER BY i.id").fetchall()
    text = {}
    for i, t in store.db.execute("SELECT issue, ref FROM refs UNION ALL "
        "SELECT issue, json_extract(data, '$.text') FROM events WHERE kind = 'comment'"):
      text.setdefault(i, []).append(t or '')
    status = {r['id']: store.status(r) for r in rows}
  vue = {}  # repo -> Vue component name -> its files
  for p in paths:
    if p.endswith('.vue'): vue.setdefault(p.split('/', 1)[0], {}).setdefault(os.path.basename(p)[:-4], []).append(p)
  out = []
  for r in rows:
    repo = r['repo']
    fs = named(refs('\n'.join([r['title'], r['body'] or '', *text.get(r['id'], [])])), paths, repo) | \
      anchored(store.loads(r['anchor']) or {}, paths, repo, vue.get(repo, {}))
    s = 'blocked' if r['blocked'] and status[r['id']] == 'todo' else status[r['id']]  # as the board
    if fs: out.append(dict(id = f'{r["prefix"]}-{r["n"]}', title = r['title'], status = s,
      files = sorted(fs)))
  return out


def docs(paths):
  '''[{doc, files}]: docs (HTML and markdown in the repos) naming files in paths.
  What a doc names is cached per size and mtime.'''
  def read(full):
    with open(full, errors = 'replace') as f: return refs(f.read(MAX))
  out = []
  for d in sorted(p for p in paths if p.endswith(DOCS)):
    repo, rel = d.split('/', 1)
    if repo not in workspace.roots: continue
    names = cached(cache, os.path.join(workspace.roots[repo], rel), read) or ()
    fs = named(names, paths, repo, os.path.dirname(d)) - {d}
    if fs: out.append(dict(doc = d, files = sorted(fs)))
  return out


def local(p):
  'The workspace path of file p, else None.'
  p = os.path.realpath(p)
  return next((k + p[len(r):] for k, r in workspace.roots.items() if p.startswith(r + '/')), None)


def touched(s, path, kind, t):
  '''Session s {id, cwd, title, state, last} or its subagents read or edited
  (kind) the file at path, relative to its cwd.  Hold cond.'''
  global touches
  p = local(os.path.join(s['cwd'] or '/', path))
  if p:
    seen.setdefault(s['id'], (s, {}))[1].setdefault(p, {})[kind] = int(t)
    touches += 1


def agents(paths):
  '''Sessions with files in paths they read or edited:
  [{session, title, run, files: {path: {read, edit}}}].'''
  out, cut = [], time.time() - DAY
  with cond:
    for sid, (s, fs) in list(seen.items()):
      if s['last'] < cut:
        del seen[sid]
        continue
      fs = {p: dict(x) for p, x in fs.items() if p in paths}
      if fs: out.append(dict(session = sid, title = s['title'], run = s['state'] == 'working', files = fs))
  return out
