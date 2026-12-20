'''Agents.  Each file (or package) here brings one kind of agent: its
sessions and their subagents, transcripts, live events (hooks), remote
actions and usage.  What an agent provides: API.md, "Agents".  The workspace
file's "agents" names the ones to use, with their settings; without it,
every agent with DEFAULT.  Adding or removing one needs a restart.'''
import importlib, json, os, pkgutil, sys
from .. import approvals, workspace
from ..core import cond

enabled, statuses = [], {}  # statuses: jmpdsk status lines by name


def config(aid):
  "An agent's settings from the workspace file, read fresh."
  return (workspace.ws.get('agents') or {}).get(aid) or {}


ALL = {}
for i in pkgutil.iter_modules(__path__):
  m = importlib.import_module('.' + i.name, __name__)
  ALL[m.ID] = m


def setup():
  names = workspace.ws.get('agents')
  for aid in set(names or ()) - set(ALL): print(f'jmpdsk: no agent "{aid}"', file = sys.stderr)
  enabled[:] = [ALL[k] for k in names if k in ALL] if names else \
    [m for m in ALL.values() if getattr(m, 'DEFAULT', False)]
  for m in enabled: m.setup()


def actions(m): return list(m.POST) + list(m.GET)


def agents_json():
  'The /_agents body.  Hold cond.'
  out = dict(sessions = [], archived = [], status = statuses, agents = [], mine = [])
  for m in enabled:
    l = m.listing()
    tag = lambda x: dict(x, agent = m.ID, agents = [dict(a, agent = m.ID) for a in x['agents']])
    out['sessions'] += map(tag, l['sessions'])
    out['archived'] += map(tag, l['archived'])
    out['mine'] += l.get('mine', [])
    out['agents'].append(dict(id = m.ID, name = m.NAME, actions = actions(m),
      modes = getattr(m, 'MODES', []), **m.usage()))
  # Claude's alone once; the agents widget still reads them
  mods = out['agents']
  for k in ('usage', 'tokens'): out[k] = next((u[k] for u in mods if u.get(k)), {})
  out['windows'] = {k: v for u in mods for k, v in (u.get('windows') or {}).items()}
  return json.dumps(out)


def runs_json():
  'The remote turn state of every agent.  Hold cond.'
  return json.dumps({k: v for m in enabled for k, v in m.runs().items()})


def hook(path):
  'The function for a POST path an agent takes events on, or None.'
  return next((m.HOOKS[path] for m in enabled if path in m.HOOKS), None)


def ask(e):
  '''POST /_approvals/ask: a hook asking for a tool approval.  {id} when an
  agent lists it for the owner, else {}: the hook answers nothing.'''
  with cond:
    a = next((a for m in enabled if hasattr(m, 'ask') for a in [m.ask(e)] if a), None)
    return 200, dict(id = approvals.add(**a)) if a else {}


def title(sid):
  'The title of session sid from the agent that has it, else None.  Hold cond.'
  return next((t for m in enabled if hasattr(m, 'title') for t in [m.title(sid)] if t), None)


def action(kind, name, q):
  '''The function for remote action name (kind GET or POST): of the agent
  q names ("agent"), else the one owning session q["id"], else the first.'''
  have = [m for m in enabled if name in getattr(m, kind)]
  if q.get('agent'): have = [m for m in have if m.ID == q['agent']]
  elif q.get('id'): have = [m for m in have if m.owns(q['id'])] or have[:1]
  return getattr(have[0], kind)[name] if have else None


def read_log(path, first, n = 200):
  'Transcript records from the agent whose file it is, else None.'
  return next((r for m in enabled for r in [m.read_log(path, first, n)] if r is not None), None)


def dirs():
  root = workspace.folder
  return sorted(os.path.join(root, d) for d in os.listdir(root)
    if not d.startswith('.') and os.path.isdir(os.path.join(root, d)))
