'Adds the jmpdsk hooks and status line to ~/.claude/settings.json, keeping what is there.'
import json, os, re, sys

PATH = os.path.expanduser('~/.claude/settings.json')
EVENTS = 'SessionStart', 'SessionEnd', 'SubagentStart', 'SubagentStop', 'PreToolUse', \
  'PostToolUse', 'PostToolUseFailure', 'Stop'


def entry(timeout = 2, **kw):
  return dict(kw, hooks = [dict(type = 'command', command = 'jmpdsk hook', timeout = timeout)])


WANT = {e: entry() for e in EVENTS} | dict(Notification = entry(matcher = 'permission_prompt'),
  PermissionRequest = entry(3600))


def ours(entries):
  return any(re.search(r'(^|/)jmpdsk hook$', h.get('command', ''))
    for e in entries for h in e.get('hooks', []))


def setup():
  try:
    with open(PATH) as f: s = json.load(f)
  except FileNotFoundError: s = {}
  except (OSError, ValueError) as e:
    return print(f'jmpdsk: {PATH}: {e}; hooks not added', file = sys.stderr)
  hooks = s.setdefault('hooks', {})
  missing = [e for e in WANT if not ours(hooks.get(e, []))]
  for e in missing: hooks.setdefault(e, []).append(WANT[e])
  status = 'statusLine' not in s
  if status: s['statusLine'] = dict(type = 'command', command = 'jmpdsk statusline')
  if not (missing or status): return
  os.makedirs(os.path.dirname(PATH), exist_ok = True)
  with open(PATH + '.tmp', 'w') as f: json.dump(s, f, indent = 2)
  os.replace(PATH + '.tmp', PATH)
