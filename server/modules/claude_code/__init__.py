'''Claude Code: sessions and agents from ~/.claude/projects, hooks,
transcripts, timers and plan usage; with --remote, sessions driven by the
Claude Agent SDK.  Settings: "modules": {"claude": {"api_key_env" |
"api_key_file" | "api_key": ...}} in the workspace file (key.py).'''
import threading
from . import agents, key, limits, remote
from ... import workspace

ID, NAME, DEFAULT = 'claude', 'Claude Code', True
MODES = ['bypassPermissions', 'acceptEdits', 'default', 'plan', 'dontAsk']
HOOKS = {'/_hook': agents.on_hook, '/_statusline': limits.on_statusline}
POST = remote.POST
GET = dict(commands = lambda q: remote.slash_commands(q['cwd']),
  models = lambda q: remote.models(q.get('cwd') or workspace.projects))
listing, read_log = agents.listing, agents.read_log


def setup(remote_on):
  if remote_on: remote.enable()
  limits.load_cache()
  agents.seed()
  if remote_on: remote.load()
  for f in (limits.tokens_loop, limits.limits_loop): threading.Thread(target = f, daemon = True).start()


def owns(sid): return sid in agents.sessions or any(a['id'] == sid for a in agents.archived())


def runs(): return remote.runs


def usage(): return dict(limits.state(), plan = not key.configured())
