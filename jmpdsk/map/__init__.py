'''The project map (JD-62): a zoomable map of the workspace's code, built
from the repos themselves on request, so it never drifts.  The server sends
data only (GET /_map); the app lays it out and draws it.

Paths are workspace paths everywhere: "<repo>/<path in repo>".  The JSON:

  {"repos": [{"key": "jmpdsk", "head": "<git HEAD or null>"}],
   "files": [{"path": "jmpdsk/jmpdsk/issues.py", "lines": 1185, "bytes": 45012,
              "class": "code", "lang": "py",
              "churn": {"commits": 12, "added": 300, "deleted": 80, "last": 1765630000}}],
   "deps": [{"from": "<path>", "to": "<path>"}],
   "cycles": [["<folder>", "<folder>", ...]],
   "coupling": [{"a": "<path>", "b": "<path>", "n": 7, "score": 0.6}],
   "issues": [{"id": "JD-12", "title": "...", "status": "doing", "files": ["<path>"]}],
   "docs": [{"doc": "<path>", "files": ["<path>"]}],
   "agents": [{"session": "<id>", "title": "...", "run": true,
               "files": {"<path>": {"read": 1765630000, "edit": 1765630100}}}],
   "bulk": ["asset", "data", "generated"],
   "groups": [{"dir": "<folder>", "name": "...", "kids": ["<name>"], "hidden": true}],
   "hidden": ["<path>"],
   "since": 1757854000}

class: code, test, doc, data, generated, config or asset (scan.py).
bulk: the classes big by nature: damped on the map, not coupled.
churn: only on living files, following renames; absent with no history.
since: the start of the history window (?days=N, default 90).
groups, hidden: the map's groups and hidden folders and files (groups.py), saved
with POST /_map/groups.

?part=agents sends {"agents": [...]} only: agents touch files often.
?part=groups sends {"groups": [...], "hidden": [...]} only.

The open maps refetch on the "map" event of /_events, whose data lists the
parts that changed: once a map was sent, a poller tells the maps when a
repo's files or HEAD change ("map": all of it) or an agent touches a file
("agents"), once until they fetch it again, and on each save of the groups
("groups").  It polls only while app
windows listen.
'''
import threading, time
from .. import workspace
from ..core import bump, cond
from . import scan, history, deps, groups, links

DAYS = 90
POLL = 1        # seconds between checks for changes
streams = 0     # /_events streams that get the map event; the poller idles without
counts = dict(map = 0, agents = 0, groups = 0)  # changes told, by part
built = False   # the maps have the current files; False once told
touches = None  # links.touches the maps have; None once told
poller = None


def tell(part):
  'Tell the maps part changed.  Hold cond.'
  counts[part] += 1
  bump('map')


def poll():
  'Tell the maps once what they have is stale.'
  global built, touches
  while True:
    time.sleep(POLL)
    if not streams: continue
    if touches is not None and touches != links.touches:
      with cond: touches = None; tell('agents')
    if built and any(scan.stale(r) or history.stale(r) for r in workspace.roots.values()):
      with cond: built = False; tell('map')


def agents(keys):
  'The agents of the repos keys, for the files of their last scan.'
  global touches
  t = links.touches
  out = links.agents({k + '/' + p for k in keys for p in scan.listed.get(workspace.roots[k], ())})
  with cond: touches = t
  return out


def save(q):
  'POST /_map/groups: replace the groups and collapsed folders; tell the maps.'
  with cond:
    d = groups.save(q)
    tell('groups')
  return 200, d


def build(q):
  'The map of every repo, or of ?repo=R only; ?part=agents: its agents only.'
  global built, poller
  keys = [k for k in workspace.roots if k in q.get('repo', workspace.roots)]
  if q.get('part') == ['agents']: return dict(agents = agents(keys))
  if q.get('part') == ['groups']: return groups.load()
  since = int(time.time() - 86400 * int(q.get('days', [DAYS])[0]))
  out = dict(repos = [], files = [], deps = [], cycles = [], coupling = [], bulk = sorted(scan.BULK), since = since)
  for k in keys:
    root, pre = workspace.roots[k], k + '/'
    out['repos'].append(dict(key = k, head = history.head(root)))
    fs = scan.files(root)
    skip = {f['path'] for f in fs if f['class'] in scan.BULK}
    churn = history.churn(root, since)
    for f in fs: f.update(path = pre + f['path'], **({'churn': churn[f['path']]} if f['path'] in churn else {}))
    out['files'] += fs
    d = deps.edges(root, [f['path'][len(pre):] for f in fs])
    out['deps'] += [{'from': pre + a, 'to': pre + b} for a, b in d['edges']]
    out['cycles'] += [[(pre + x).rstrip('/') for x in c] for c in d['cycles']]
    out['coupling'] += [dict(c, a = pre + c['a'], b = pre + c['b']) for c in history.coupling(root, since, skip)]
  paths = {f['path'] for f in out['files']}
  out.update(issues = links.issues(paths), docs = links.docs(paths), agents = agents(keys), **groups.load())
  with cond:
    built = True
    if not poller: (poller := threading.Thread(target = poll, daemon = True)).start()
  return out
