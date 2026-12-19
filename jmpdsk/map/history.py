'''Git history: churn and change coupling.  One git log pass per
repo, cached in memory by HEAD; renames are followed newest first.'''
import subprocess
from collections import Counter
from itertools import combinations

LARGE = 30  # commits touching more files are skipped for coupling
MIN = 5     # shared commits for a coupled pair, as CodeMaat
CAP = 200   # coupled pairs returned
cache = {}  # root: (head, since, commits)


def git(root, *a):
  r = subprocess.run(['git', *a], cwd = root, capture_output = True)
  if not r.returncode: return r.stdout.decode(errors = 'replace')


def head(root):
  'The git HEAD commit of the repo at root, or None.'
  out = git(root, 'rev-parse', '-q', '--verify', 'HEAD')
  return out.strip() if out else None


def stale(root):
  'Whether HEAD moved since the history was read.'
  return root in cache and cache[root][0] != head(root)


def parse(out):
  '''Commits of git log --raw --numstat -z, newest first: [(time, files
  touched, {living path: [added, deleted]})].  A file counts where its
  content changed; older names map to the current one.'''
  alias, commits = {}, []
  for chunk in out.split('\x01')[1:]:
    toks = iter(chunk.split('\0'))
    t, cur, fs, up, size = int(next(toks)), {}, {}, {}, 0
    for s in toks:
      s = s.lstrip('\n')
      if s[:1] == ':':
        m, size = s.split(), size + 1
        st = m[4][0]
        old = next(toks)
        new = next(toks) if st in 'RC' else old
        p = alias.get(new, new)
        if p and st != 'D' and m[2] != m[3]: cur[new] = p; fs[p] = [0, 0]
        if st in 'ADR': up[new] = None  # older history on new is another file's
        if st == 'R': up[old] = p
      elif s:
        a, d, new = s.split('\t')
        if not new: next(toks); new = next(toks)
        if new in cur: fs[cur[new]] = [0 if x == '-' else int(x) for x in (a, d)]  # - for binary
    alias.update(up)
    commits.append((t, size, fs))
  return commits


def commits(root, since):
  'Commits since the time since, from one git log of HEAD cached until HEAD moves.'
  h = head(root)
  if not h: return []
  hit = cache.get(root)
  if not (hit and hit[0] == h and hit[1] <= since):
    out = git(root, 'log', '--no-merges', '-M', '--raw', '--numstat', '-z', '--format=%x01%ct',
      f'--max-age={since}', h)
    hit = cache[root] = h, since, parse(out or '')
  return [c for c in hit[2] if c[0] >= since]


def churn(root, since):
  '''{path: {commits, added, deleted, last}} for living files changed since
  the time since, following renames to the current path.'''
  out = {}
  for t, _, fs in commits(root, since):
    for p, (a, d) in fs.items():
      c = out.setdefault(p, dict(commits = 0, added = 0, deleted = 0, last = t))
      c.update(commits = c['commits'] + 1, added = c['added'] + a, deleted = c['deleted'] + d,
        last = max(c['last'], t))
  return out


def coupling(root, since, skip = ()):
  '''Pairs of living files that changed together since the time since:
  [{a, b, n (shared commits), score (0..1)}], strongest first, capped.
  Large commits (mass renames, formatting) are skipped, and files in skip.
  The score is shared commits over the pair's mean commits.'''
  n, pairs = Counter(), Counter()
  for _, size, fs in commits(root, since):
    if size > LARGE: continue
    fs = [p for p in fs if p not in skip]
    n.update(fs)
    pairs.update(combinations(sorted(fs), 2))
  out = [dict(a = a, b = b, n = k, score = round(2 * k / (n[a] + n[b]), 2))
    for (a, b), k in pairs.items() if MIN <= k]
  return sorted(out, key = lambda c: (-c['score'], -c['n'], c['a'], c['b']))[:CAP]
