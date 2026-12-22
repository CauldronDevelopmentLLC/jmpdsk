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


def repair(h, cmd):
  'A jmpdsk command at a path that is gone (jmpdsk moved) becomes plain jmpdsk: true if so.'
  c = h.get('command', '')
  if not re.fullmatch(r'\S+/jmpdsk ' + cmd, c) or os.path.exists(os.path.expanduser(c.split()[0])): return False
  h['command'] = 'jmpdsk ' + cmd
  return True


def setup():
  try:
    with open(PATH) as f: s = json.load(f)
  except FileNotFoundError: s = {}
  except (OSError, ValueError) as e:
    return print(f'jmpdsk: {PATH}: {e}; hooks not added', file = sys.stderr)
  hooks = s.setdefault('hooks', {})
  missing = [e for e in WANT if not ours(hooks.get(e, []))]
  for e in missing: hooks.setdefault(e, []).append(WANT[e])
  fixed = [repair(h, 'hook') for es in hooks.values() for e in es for h in e.get('hooks', [])]
  status = 'statusLine' not in s
  if status: s['statusLine'] = dict(type = 'command', command = 'jmpdsk statusline')
  else: fixed.append(repair(s['statusLine'], 'statusline'))
  if not (missing or status or any(fixed)): return
  os.makedirs(os.path.dirname(PATH), exist_ok = True)
  with open(PATH + '.tmp', 'w') as f: json.dump(s, f, indent = 2)
  os.replace(PATH + '.tmp', PATH)
