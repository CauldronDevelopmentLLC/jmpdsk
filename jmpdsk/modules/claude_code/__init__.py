'''Claude Code: sessions and agents from ~/.claude/projects, hooks,
transcripts, timers and plan usage; with --remote, sessions driven by the
Claude Agent SDK, each on an account (key.py), and the Claude login
(login.py).  Settings: "modules": {"claude": {"api_key_env" | "api_key_file"
| "api_key" | "openrouter_key_env" | ...: ...}} in the workspace file.'''
import threading
from . import agents, key, limits, login, remote
from ... import approvals, workspace

ID, NAME, DEFAULT = 'claude', 'Claude Code', True
MODES = ['bypassPermissions', 'acceptEdits', 'default', 'plan', 'dontAsk']
HOOKS = {'/_hook': agents.on_hook, '/_statusline': limits.on_statusline}
POST = dict(remote.POST, login = login.login, logout = login.logout)
GET = dict(remote.GET, commands = lambda q: remote.slash_commands(q['cwd']),
  accounts = lambda q: dict(accounts = key.available(), default = key.default(),
    current = remote.accounts.get(q.get('parent'))),
  models = lambda q: remote.models(q.get('cwd') or workspace.projects))
listing, read_log, ask = agents.listing, agents.read_log, agents.on_ask


def setup(remote_on):
  key.setup()
  if remote_on: remote.enable()
  limits.load_cache()
  agents.seed()
  if remote_on: remote.load()
  for f in (limits.tokens_loop, limits.limits_loop): threading.Thread(target = f, daemon = True).start()


def owns(sid): return sid in agents.sessions or any(a['id'] == sid for a in agents.archived())


def runs():
  'Each run with its open asks, from the approvals store.'
  return {sid: dict(r, asks = {a['id']: a for a in approvals.pending.values() if a['session'] == sid})
    for sid, r in remote.runs.items()}


def usage():
  return dict(limits.state(), plan = login.subscribed(), login = login.info(),
    accounts = key.available(), account = key.default())
