'''Agent modules.  Each file (or package) here brings one kind of agent: its
sessions and agents, transcripts, live events (hooks), remote actions and
usage.  What a module provides: API.md, "Modules".  The workspace file's
"modules" names the ones to use, with their settings; without it, every
module with DEFAULT.  Adding or removing one needs a restart.'''
import importlib, json, os, pkgutil, sys
from .. import approvals, workspace
from ..core import cond

enabled, statuses = [], {}  # statuses: jmpdsk status lines by name
remote = False


def config(mid):
  "A module's settings from the workspace file, read fresh."
  return (workspace.ws.get('modules') or {}).get(mid) or {}


ALL = {}
for i in pkgutil.iter_modules(__path__):
  m = importlib.import_module('.' + i.name, __name__)
  ALL[m.ID] = m


def setup(remote_on):
  global remote
  names = workspace.ws.get('modules')
  for mid in set(names or ()) - set(ALL): print(f'jmpdsk: no module "{mid}"', file = sys.stderr)
  enabled[:] = [ALL[k] for k in names if k in ALL] if names else \
    [m for m in ALL.values() if getattr(m, 'DEFAULT', False)]
  remote = remote_on
  for m in enabled: m.setup(remote_on)


def actions(m): return list(m.POST) + list(m.GET) if remote else []


def agents_json():
  'The /_agents body.  Hold cond.'
  out = dict(sessions = [], archived = [], status = statuses, modules = [], remote = remote, mine = [])
  for m in enabled:
    l = m.listing()
    tag = lambda x: dict(x, module = m.ID, agents = [dict(a, module = m.ID) for a in x['agents']])
    out['sessions'] += map(tag, l['sessions'])
    out['archived'] += map(tag, l['archived'])
    out['mine'] += l.get('mine', [])
    out['modules'].append(dict(id = m.ID, name = m.NAME, actions = actions(m),
      modes = getattr(m, 'MODES', []), **m.usage()))
  # Before modules these were Claude's alone; the agents widget still reads them
  mods = out['modules']
  for k in ('usage', 'tokens'): out[k] = next((u[k] for u in mods if u.get(k)), {})
  out['windows'] = {k: v for u in mods for k, v in (u.get('windows') or {}).items()}
  return json.dumps(out)


def runs_json():
  'The remote turn state of every module.  Hold cond.'
  return json.dumps({k: v for m in enabled for k, v in m.runs().items()})


def hook(path):
  'The function for a POST path a module takes events on, or None.'
  return next((m.HOOKS[path] for m in enabled if path in m.HOOKS), None)


def ask(e):
  '''POST /_approvals/ask: a hook asking for a tool approval.  {id} when a
  module lists it for the owner, else {}: the hook answers nothing.'''
  with cond:
    a = next((a for m in enabled if hasattr(m, 'ask') for a in [m.ask(e)] if a), None)
    return 200, dict(id = approvals.add(**a)) if a else {}


def action(kind, name, q):
  '''The function for remote action name (kind GET or POST): of the module
  q names ("module"), else the one owning session q["id"], else the first.'''
  have = [m for m in enabled if name in getattr(m, kind)] if remote else []
  if q.get('module'): have = [m for m in have if m.ID == q['module']]
  elif q.get('id'): have = [m for m in have if m.owns(q['id'])] or have[:1]
  return getattr(have[0], kind)[name] if have else None


def read_log(path, offset):
  'Transcript records from the module whose file it is, else None.'
  return next((r for m in enabled for r in [m.read_log(path, offset)] if r is not None), None)


def dirs():
  root = workspace.projects
  return sorted(os.path.join(root, d) for d in os.listdir(root)
    if not d.startswith('.') and os.path.isdir(os.path.join(root, d)))
