'''Claude Code: sessions and agents from ~/.claude/projects, hooks,
transcripts, timers and plan usage; sessions driven by the Claude Agent SDK, each on an account (key.py), and the Claude login
(login.py); export and import of sessions (transfer.py).  Settings:
"agents": {"claude": {"api_key_env" | "api_key_file" | "api_key" |
"openrouter_key_env" | ...: ...}} in the workspace file.'''
import threading
from . import key, limits, login, remote, sessions, settings, transfer
from ... import approvals, workspace

ID, NAME, DEFAULT = 'claude', 'Claude Code', True
MODES = ['bypassPermissions', 'acceptEdits', 'default', 'plan', 'dontAsk']


def on_statusline(d):
  limits.on_statusline(d)
  sessions.on_statusline(d)


HOOKS = {'/_hook': sessions.on_hook, '/_statusline': on_statusline}
POST = dict(remote.POST, login = login.login, logout = login.logout, **{'import': transfer.import_})
GET = dict(remote.GET, export = transfer.export, commands = lambda q: remote.slash_commands(q['cwd']),
  accounts = lambda q: dict(accounts = key.available(), default = key.default(),
    current = remote.accounts.get(q.get('parent'))),
  models = lambda q: remote.models(q.get('cwd') or workspace.folder))
listing, read_log, ask = sessions.listing, sessions.read_log, sessions.on_ask


def setup():
  settings.setup()
  key.setup()
  remote.enable()
  limits.load_cache()
  sessions.seed()
  remote.load()
  for f in (limits.tokens_loop, limits.limits_loop): threading.Thread(target = f, daemon = True).start()


def title(sid): return sessions.sessions.get(sid, {}).get('title')


def owns(sid): return sid in sessions.sessions or any(a['id'] == sid for a in sessions.archived())


def runs():
  'Each run with its open asks, from the approvals store.'
  return {sid: dict(r, asks = {a['id']: a for a in approvals.pending.values() if a['session'] == sid})
    for sid, r in remote.runs.items()}


def usage():
  return dict(limits.state(), plan = login.subscribed(), login = login.info(),
    accounts = key.available(), account = key.default())
