'''Dependencies from a small import scanner (Python imports, JS and
Vue imports, C and C++ includes).  Approximate by design: regular
expressions, no parser, and only edges to files of the repo.'''
import os, posixpath, re
from .scan import cached

LANGS = {'.py': 'py', '.vue': 'js', '.c': 'c'}
LANGS.update((e, 'js') for e in '.js .mjs .cjs .jsx .ts .tsx .mts .cts'.split())
LANGS.update((e, 'c') for e in '.cc .cpp .cxx .h .hh .hpp .hxx .ipp .inl'.split())
JS_EXTS = ('', '.js', '.ts', '.vue', '.mjs', '.cjs', '.jsx', '.tsx', '.mts', '.json')
C_ROOTS = ('src', 'include')
MAX = 1 << 20  # Larger files are bundles or data

PY_FROM = re.compile(r'^[ \t]*from[ \t]+(\.*)([\w.]*)[ \t]+import[ \t]+(\([^)]*\)|[^\n#;]*)', re.M)
PY_IMPORT = re.compile(r'^[ \t]*import[ \t]+([^\n#;]+)', re.M)
JS = re.compile(r'''(?:\bfrom|\bimport|\brequire)\s*\(?\s*(['"])([^'"\n]+)\1''')
C = re.compile(r'^[ \t]*#[ \t]*include[ \t]*["<]([^">\n]+)[">]', re.M)
ALIAS = re.compile(r'''['"]?([@~#][\w/-]*)['"]?\s*:[^'"\n]*?['"](\.[\w./-]*)['"]''')

cache = {}  # absolute path: (size, mtime, imports)


def norm(p):
  p = posixpath.normpath(p)
  return '' if p == '.' else p


def ancestors(d):
  'd and its parents up to the repo root ("").'
  while True:
    yield d
    if not d: return
    d = posixpath.dirname(d)


def firsts(s):
  'The first word of each comma separated item: "a as b, c" gives a, c.'
  return [n.split()[0] for n in s.strip('()').split(',') if n.split()]


def parse(lang, text):
  if lang == 'js': return [m[1] for m in JS.findall(text)]
  if lang == 'c': return C.findall(text)
  return [(len(dots), mod, tuple(firsts(names))) for dots, mod, names in PY_FROM.findall(text)] + \
    [(0, mod, ()) for s in PY_IMPORT.findall(text) for mod in firsts(s)]


def imports(root, path, lang):
  'The file\'s raw imports, cached per size and mtime.'
  def read(full):
    if os.path.getsize(full) > MAX: return []
    with open(full, encoding = 'utf-8', errors = 'replace') as f: return parse(lang, f.read())
  return cached(cache, os.path.join(root, path), read) or []


def aliases(root, paths):
  '''{folder: {alias: target folder}} from the vite and nuxt configs; a file
  takes those of its nearest folder with a config.'''
  out = {}
  for p in paths:
    name, d = posixpath.basename(p), posixpath.dirname(p)
    if not re.match(r'(vite|nuxt)\.config\.[mc]?[jt]s$', name): continue
    a = out.setdefault(d, {})
    if name.startswith('nuxt'):
      src = posixpath.join(d, 'app')
      src = src if any(q.startswith(src + '/') for q in paths) else d
      a.update({'~': src, '@': src, '~~': d, '@@': d})
    try:
      with open(os.path.join(root, p), encoding = 'utf-8') as f: text = f.read()
    except OSError: continue
    a.update((k, norm(posixpath.join(d, v))) for k, v in ALIAS.findall(text))
  return out


def find_py(paths, path, imp):
  level, mod, names = imp
  parts = mod.split('.') if mod else []
  if level: bases = [norm(posixpath.join(posixpath.dirname(path), *['..'] * (level - 1)))]
  else: bases = list(ancestors(posixpath.dirname(path)))
  def find(ps):
    'The module ps, else its longest parent that is a module.'
    for n in range(len(ps), -1 if level else 0, -1):
      for b in bases:
        p = posixpath.join(b, *ps[:n])
        for f in ((p + '.py',) if n else ()) + (posixpath.join(p, '__init__.py'),):
          if f in paths: return f
  pkg = find(parts)
  subs = {find(parts + [n]) for n in names if n != '*'} - {pkg, None}
  return sorted(subs) or ([pkg] if pkg else [])


def find_js(paths, aliases, path, spec):
  d = posixpath.dirname(path)
  if spec.startswith('.'): base = posixpath.join(d, spec)
  else:
    a = next((aliases[x] for x in ancestors(d) if x in aliases), {})
    k = next((k for k in sorted(a, key = len, reverse = True) if spec == k or spec.startswith(k + '/')), None)
    if k is None: return []
    base = a[k] + spec[len(k):]
  base = norm(base.split('?')[0])
  for p in (base + e for e in JS_EXTS) if base else ():
    if p in paths: return [p]
  for e in JS_EXTS[1:]:
    if posixpath.join(base, 'index' + e) in paths: return [posixpath.join(base, 'index' + e)]
  return []


def find_c(paths, path, spec):
  d = posixpath.dirname(path)
  for b in list(ancestors(d)) + list(C_ROOTS):
    p = norm(posixpath.join(b, spec))
    if p in paths: return [p]
  return []


def cycles(edges):
  'Strongly connected components of size > 1 of the folder graph (Tarjan).'
  g = {}
  for a, b in edges:
    a, b = posixpath.dirname(a), posixpath.dirname(b)
    if a != b: g.setdefault(a, set()).add(b)
  index, low, stack, on, out = {}, {}, [], set(), []
  for v0 in sorted(g):
    if v0 in index: continue
    work = [(v0, iter(sorted(g.get(v0, ()))))]
    index[v0] = low[v0] = len(index)
    stack.append(v0); on.add(v0)
    while work:
      v, it = work[-1]
      w = next(it, None)
      if w is None:
        work.pop()
        if work: low[work[-1][0]] = min(low[work[-1][0]], low[v])
        if low[v] == index[v]:
          c = []
          while True:
            w = stack.pop(); on.discard(w); c.append(w)
            if w == v: break
          if len(c) > 1: out.append(sorted(c))
      elif w not in index:
        index[w] = low[w] = len(index)
        stack.append(w); on.add(w)
        work.append((w, iter(sorted(g.get(w, ())))))
      elif w in on: low[v] = min(low[v], index[w])
  return sorted(out)


def edges(root, paths):
  '''Imports between the repo's files: {edges: [(from, to)], cycles: [[folder, ...]]},
  repo relative.  Only edges that resolve to a file in paths; cycles are
  between folders, the repo root being "".'''
  paths = set(paths)
  al = aliases(root, paths)
  out = set()
  for path in sorted(paths):
    lang = LANGS.get(posixpath.splitext(path)[1])
    if not lang: continue
    for imp in imports(root, path, lang):
      if lang == 'py': to = find_py(paths, path, imp)
      elif lang == 'js': to = find_js(paths, al, path, imp)
      else: to = find_c(paths, path, imp)
      out.update((path, t) for t in to if t != path)
  out = sorted(out)
  return dict(edges = out, cycles = cycles(out))
