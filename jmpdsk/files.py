'''Repo files: a repo's listing (/_files) in git's view, or every file, and
any one file under it (/<repo>/<path>).  Files outside the repos are at
/_f/<absolute path>, found by typed paths (complete).  Files served lately are
watched for changes.'''
import mimetypes, os, stat, subprocess, tempfile, time
from itertools import islice
from urllib.parse import quote
from .core import cond

SKIP = {'.git', 'node_modules', '__pycache__', '.venv', 'dist', 'build'}  # walking a non-git folder
MAX = 50000     # files in a listing of all files
TTL = 5         # seconds a listing is cached
VIEWED = 100    # files watched
HITS = 50       # names completing a path
OUTSIDE = '_f'  # stands for a repo in the URLs of files outside them: the root folder
RENDER = ('text/html', 'text/css', 'text/javascript', 'application/javascript', 'application/pdf', 'image/')
cache = {}      # (root, all) -> (time, listing)
viewed = {}     # path -> [URL, mtime] of files served lately, oldest first


def walk(root, skip):
  for d, dirs, files in os.walk(root):
    dirs[:] = [x for x in dirs if x not in skip]
    for f in files: yield os.path.relpath(os.path.join(d, f), root)


def listing(root, every = False):
  '''Files under folder root: git's view (tracked and untracked, not ignored),
  else walked; with every, all files but .git, at most MAX.'''
  hit = cache.get((root, every))
  if hit and time.time() - hit[0] < TTL: return hit[1]
  out = None
  if not every:
    r = subprocess.run(['git', 'ls-files', '--cached', '--others', '--exclude-standard', '-z'],
      cwd = root, capture_output = True)
    if not r.returncode: out = set(r.stdout.decode(errors = 'replace').split('\0')[:-1])
  if out is None: out = list(islice(walk(root, {'.git'} if every else SKIP), MAX + 1))
  d = dict(files = sorted(out)[:MAX], all = every, truncated = len(out) > MAX)
  cache[root, every] = time.time(), d
  return d


def stats(root, rel):
  '''{name: [lines, mtime]} of the files in folder rel under root, lines None
  if binary (the map's cached counts), symlinks left out; None if rel is no
  folder there.'''
  from .map import scan  # scan imports this module
  d = os.path.realpath(os.path.join(root, rel))
  if not (d == root or d.startswith(root + '/')) or '.git' in rel.split('/') or not os.path.isdir(d): return
  out = {}
  for e in os.scandir(d):
    if e.is_file(follow_symlinks = False) and (f := scan.cached(scan.cache, e.path, scan.facts, s := e.stat())):
      out[e.name] = [None if f[1] else f[0], int(s.st_mtime)]
  return out


def resolve(root, rel):
  'The file rel under folder root, symlinks resolved; None if not a file, outside root or in .git.'
  p, base = os.path.realpath(os.path.join(root, rel)), root.rstrip('/') + '/'
  if p.startswith(base) and '.git' not in p[len(base):].split('/') and os.path.isfile(p): return p


def complete(typed, folder, roots):
  '''A path as typed, absolute, ~/ or relative to folder: {url, names, up}:
  its URL if it is a file, in its repo (roots: name -> folder) if it has one,
  the names in its folder that start with its last part, that very name first,
  then folders, which end in a /, and the folder above, absolute (None at /).'''
  if typed == '~': return dict(url = None, names = ['~/'], up = None)
  p = os.path.join(folder, os.path.expanduser(typed))
  d, start = os.path.split(p)
  d = os.path.normpath(d)
  names, url = [], None
  try:
    with os.scandir(d) as l: names = [e.name + '/' * e.is_dir() for e in l
      if e.name.lower().startswith(start.lower()) and (e.name[0] != '.' or start[:1] == '.')]
  except OSError: pass
  if resolve('/', p):
    repo, root = next(((k, r) for k, r in roots.items() if resolve(r, p)), (OUTSIDE, '/'))
    url = quote(f'/{repo}/' + os.path.relpath(resolve(root, p), root))
  return dict(url = url, names = sorted(names, key = lambda n: (n.rstrip('/') != start, n[-1] != '/', n.lower()))[:HITS],
    up = None if d == '/' else os.path.join(os.path.dirname(d), ''))


def kind(p):
  'Content type: the real one where a browser renders it, else text/plain unless binary.'
  t = mimetypes.guess_type(p)[0]
  if t and t.startswith(RENDER): return t + '; charset=utf-8' * t.startswith('text/')
  with open(p, 'rb') as f: binary = b'\0' in f.read(8192)
  return t or 'application/octet-stream' if binary else 'text/plain; charset=utf-8'


def stamp(p):
  'File p\'s version: mtime, inode and size; mtime alone misses a change in the clock\'s tick.'
  s = os.stat(p)
  return f'{s.st_mtime_ns}-{s.st_ino}-{s.st_size}'


def write(p, data, version = None):
  '''Replace file p with bytes data, atomically, its mode kept: (200,
  {version}), or (409, {error, version}) if version is given and not p's.'''
  fd, tmp = tempfile.mkstemp(dir = os.path.dirname(p), prefix = '.' + os.path.basename(p) + '.')
  try:
    with os.fdopen(fd, 'wb') as f: f.write(data)
    os.chmod(tmp, stat.S_IMODE(os.stat(p).st_mode))
    with cond:
      v = stamp(p)
      if version is not None and version != v: return 409, dict(error = 'Changed on disk', version = v)
      os.replace(tmp, p)
      return 200, dict(version = stamp(p))
  finally:
    if os.path.exists(tmp): os.remove(tmp)


def see(p, url):
  'File p was served at url: watch it.'
  with cond:
    viewed.pop(p, None)
    viewed[p] = [url, mtime(p)]
    while len(viewed) > VIEWED: del viewed[next(iter(viewed))]


def changed():
  'URLs of watched files changed since the last call.'
  out = []
  with cond:
    for p, v in viewed.items():
      t = mtime(p)
      if t != v[1]:
        v[1] = t
        out.append(v[0])
  return out


def mtime(p):
  try: return os.stat(p).st_mtime_ns
  except OSError: pass
