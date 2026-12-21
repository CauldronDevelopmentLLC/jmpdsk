'''Claude Code sessions and agents, from hooks and transcripts.

Hooks POST to /_hook.  Archived sessions (~/.claude/archive/<project>/) are
listed read-only.'''
from datetime import datetime
import glob, json, os, threading, time
from . import remote, timers
from ... import approvals
from ...core import read_json, trim
from ...map import links

PROJECTS = os.path.realpath(os.path.expanduser('~/.claude/projects'))
ARCHIVE = os.path.realpath(os.path.expanduser('~/.claude/archive'))
TOUCH = dict(Read = 'read', Grep = 'read', Edit = 'edit', MultiEdit = 'edit', Write = 'edit', NotebookEdit = 'edit')
sessions, repos = {}, {}


def repo_of(cwd):
  if cwd not in repos:
    d = cwd
    while d != '/' and not os.path.exists(os.path.join(d, '.git')):
      d = os.path.dirname(d)
    repos[cwd] = os.path.basename(d if d != '/' else cwd)
  return repos[cwd]


def tail_info(path):
  'cwd and title from the last 256 KiB of a session transcript.'
  info = {}
  try:
    with open(path, 'rb') as f:
      at = max(0, os.path.getsize(path) - 262144)
      f.seek(at)
      lines = f.read().split(b'\n')[bool(at):]  # the first may be partial
  except OSError: lines = []
  for line in reversed(lines):
    try: r = json.loads(line)
    except ValueError: continue
    for k in ('cwd', 'customTitle', 'agentName', 'aiTitle'):
      if k in r: info.setdefault(k, r[k])
  info['title'] = info.get('customTitle') or info.get('agentName') or \
    info.get('aiTitle') or ''
  return info


def context_of(path):
  'Context tokens and model of the last model call in a transcript.'
  try:
    with open(path, 'rb') as f:
      f.seek(max(0, os.path.getsize(path) - 131072))
      lines = f.read().split(b'\n')[1:]
  except OSError: return {}
  for line in reversed(lines):
    if b'"usage"' not in line: continue
    try: m = json.loads(line).get('message') or {}
    except ValueError: continue
    u = m.get('usage') if isinstance(m, dict) else None
    if u: return dict(model = m.get('model', ''), ctx = sum(u.get(k) or 0 for k in
      ('input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens', 'output_tokens')))
  return {}


def interrupted(path):
  'The transcript ends with an interruption: a stopped agent, which sends no hook.'
  try:
    with open(path, 'rb') as f:
      f.seek(max(0, os.path.getsize(path) - 4096))
      return b'[Request interrupted by user' in f.read().rstrip().rsplit(b'\n', 1)[-1]
  except OSError: return False


def epoch(t):
  'A transcript timestamp in epoch seconds, or None.'
  try: return datetime.fromisoformat(t.replace('Z', '+00:00')).timestamp()
  except (AttributeError, ValueError): return None


def first_time(path):
  'Time of the first record in a transcript'
  try:
    with open(path) as f: return epoch(json.loads(f.readline()).get('timestamp'))
  except (OSError, ValueError): return None


def session(sid, path, t):
  s = sessions.get(sid)
  if s is None:
    info = tail_info(path)
    cwd = info.get('cwd', '')
    s = sessions[sid] = dict(
      id = sid, path = path, cwd = cwd, repo = repo_of(cwd) if cwd else '',
      title = info['title'], started = t, last = t, state = 'idle',
      tool = None, agents = {}, timers = {})
  return s


def agent_base(s, aid):
  # An agent's files: subagents/agent-<id> or, in a workflow, subagents/workflows/<run>/
  d = os.path.join(s['path'][:-6], 'subagents')
  found = glob.glob(d + '/workflows/*/agent-' + aid + '.meta.json')
  base = os.path.join(d, 'agent-' + aid)
  return base if os.path.exists(base + '.meta.json') or not found else found[0][:-10]


def agent(s, aid, t):
  a = s['agents'].get(aid)
  base = agent_base(s, aid)
  if a is None:
    a = s['agents'][aid] = dict(id = aid, path = base + '.jsonl', started = t,
      last = t, finished = False, desc = '', type = '', tool = None)
  if not a['desc']:
    meta = read_json(base + '.meta.json')
    a['desc'] = meta.get('description', a['desc'])
    a['type'] = a['type'] or meta.get('agentType', '')
  return a


def agent_of(sid, aid):
  'A listed agent of session sid by its id from Claude Code, else None.'
  aid = (aid or '').removeprefix('agent-')
  return aid if aid in sessions.get(sid, {}).get('agents', {}) else None


def settle(ev, e, sid, aid):
  'Drop what waited on the owner and was settled elsewhere, or can wait no more.'
  def gone(a, inp):
    if a['session'] != sid: return False
    # A new process, or none; compacting keeps the process and its agents' asks
    if ev == 'SessionEnd' or ev == 'SessionStart' and e.get('source') != 'compact': return True
    if a['agent'] != aid: return False
    if not a['tool']: return ev != 'Notification'  # a terminal prompt: the agent moved on
    if ev in ('Stop', 'SubagentStop'): return True
    # The tool ran: answered in its terminal
    return ev in ('PostToolUse', 'PostToolUseFailure') and \
      (a['tool'], inp) == (e.get('tool_name'), e.get('tool_input'))
  approvals.cancel(gone, ev)


def on_hook(e):
  ev, t, sid = e.get('hook_event_name'), time.time(), e.get('session_id')
  path = e.get('transcript_path')
  if not sid or not path: return
  s = session(sid, os.path.expanduser(path), t)
  if e.get('cwd') and not s['cwd']: s['cwd'], s['repo'] = e['cwd'], repo_of(e['cwd'])
  aid = (e.get('agent_id') or '').removeprefix('agent-')
  if aid and aid not in s['agents'] and ev != 'SubagentStart' and \
    not os.path.exists(agent_base(s, aid) + '.meta.json'): aid = ''  # internal
  settle(ev, e, sid, aid or None)
  if ev == 'Notification':  # changes no state; a permission prompt waits in its terminal
    if e.get('notification_type') == 'permission_prompt' and \
      not any(a['session'] == sid for a in approvals.pending.values()):
      approvals.add(sid, aid or None, None, {}, e.get('message') or 'Waiting for permission')
    return
  if ev in ('SessionStart', 'SessionEnd'):
    # Agents die with their session's process; they never send SubagentStop
    for a in s['agents'].values():
      if not a['finished']: a['stopped'], a['busy'] = True, None
  if not aid:  # a subagent stopped by its session
    for a in s['agents'].values():
      if not a['finished'] and not a.get('stopped') and interrupted(a['path']): a['stopped'], a['busy'] = True, None
  x = agent(s, aid, t) if aid else s
  x['last'] = t
  if aid and ev != 'SessionStart': x['stopped'] = False
  # A tool call between PreToolUse and PostToolUse: the agent waits on it
  if ev == 'PreToolUse': x['busy'] = t
  elif ev in ('PostToolUse', 'PostToolUseFailure', 'Stop', 'SubagentStop', 'SessionEnd'):
    x['busy'] = None
  if ev in ('PostToolUse', 'Stop', 'SubagentStop', 'SessionStart'):
    x.update(context_of(x['path']))
  if ev in ('PreToolUse', 'PostToolUse'):
    x['tool'] = dict(name = e.get('tool_name'), input = trim(e.get('tool_input')))
  if ev == 'PostToolUse':
    timers.on_tool(s['timers'], e.get('tool_name'), e.get('tool_input'), e.get('tool_response'), t)
    kind, inp = TOUCH.get(e.get('tool_name')), e.get('tool_input') or {}
    p = kind and (inp.get('file_path') or inp.get('notebook_path') or inp.get('path'))
    if p: links.touched(s, p, kind, t)  # the file a tool read or edited, for the map
  if aid:
    x['finished'] = ev == 'SubagentStop'
    if ev == 'SubagentStart': x['type'] = e.get('agent_type') or x['type']
  states = dict(SessionStart = 'idle', Stop = 'idle', SessionEnd = 'ended')
  if ev in states: s['state'] = states[ev]
  elif not aid or s['state'] == 'ended': s['state'] = 'working'
  if ev == 'SessionStart': s['started'] = t
  if ev == 'SessionEnd': s['timers'].clear()
  elif ev == 'SessionStart' and e.get('source') != 'compact': timers.process_ended(s['timers'])
  if ev == 'Stop' and not s['title']:  # a new session gets its title later
    s['title'] = tail_info(s['path'])['title']


def on_statusline(d):
  'Claude Code\'s own name for the session, so /rename shows at once.'
  s = sessions.get(d.get('session_id'))
  if s and d.get('session_name'): s['title'] = d['session_name']


def on_ask(e):
  '''A PermissionRequest hook: an approval for the owner, unless this server
  drives the session (its can_use_tool asks the owner).  Hold cond.'''
  sid = e.get('session_id')
  if not e.get('tool_name') or sid in remote.clients: return
  on_hook(e)
  if sid in sessions: return dict(session = sid, agent = agent_of(sid, e.get('agent_id')),
    tool = e['tool_name'], inp = e.get('tool_input') or {})


def seed():
  'Rebuild every session, its agents and live timers from ~/.claude/projects: none times out.'
  now = time.time()
  for path in glob.glob(PROJECTS + '/*/*.jsonl'):
    t = os.path.getmtime(path)
    agents = [(p, os.path.getmtime(p)) for p in
      glob.glob(path[:-6] + '/subagents/agent-*.jsonl') +
      glob.glob(path[:-6] + '/subagents/workflows/*/agent-*.jsonl')]
    s = session(os.path.basename(path)[:-6], path, t)
    s['started'] = first_time(path) or t
    s['state'] = 'idle' if now - 3600 < t else 'ended'
    s.update(context_of(path))
    if s['state'] != 'ended': s['timers'] = timers.rebuild(path)
    for p, at in agents:
      a = agent(s, os.path.basename(p)[6:-6], at)
      a['started'] = first_time(p) or at
      a.update(context_of(p))
      # Workflow agents' meta has no "finished"; quiet for 10 min counts as done
      a['finished'] = read_json(p[:-6] + '.meta.json').get('finished', at < now - 600)
      # Unfinished but stopped, or silent for 10 min: most likely died with its session
      a['stopped'] = not a['finished'] and (at < now - 600 or interrupted(p))


archive_info = {}  # archived transcript path -> session info

def archived():
  'Every archived session, read again only when its file changes.'
  out = []
  for path in glob.glob(ARCHIVE + '/*/*.jsonl'):
    t = os.path.getmtime(path)
    a = archive_info.get(path)
    if a is None or a['last'] != t:
      info = tail_info(path)
      cwd = info.get('cwd', '')
      a = archive_info[path] = dict(id = os.path.basename(path)[:-6], path = path, cwd = cwd,
        repo = repo_of(cwd) if cwd else '', title = info['title'],
        started = first_time(path) or t, last = t, state = 'archived', agents = [])
    out.append(a)
  return out


def ghost(s):
  'An ended session that never wrote a transcript, e.g. a CLI started only to ask it something.'
  return s['state'] == 'ended' and not s.get('keep') and not os.path.exists(s['path'])


def listing():
  'Sessions and archived sessions for /_agents.  Hold cond.'
  now, arch = time.time(), archived()
  ids = {a['id'] for a in arch}
  for s in [s for s in sessions.values() if ghost(s)]: del sessions[s['id']]
  live = [s for s in sessions.values() if s['id'] not in ids]  # however old: Archive puts one away
  # A cwd's durable jobs go to its latest open session, unless a session has them
  owner, have = {}, {j for s in live for j in s['timers']}
  for s in live:
    o = owner.get(s['cwd'])
    if s['state'] != 'ended' and (o is None or o['last'] < s['last']): owner[s['cwd']] = s
  out = []
  for s in live:
    extra = {k: j for k, j in timers.durable(s['cwd']).items() if k not in have} \
      if owner.get(s['cwd']) is s else {}
    out.append(dict(s, account = remote.accounts.get(s['id']), settings = remote.settings.get(s['id']),
      asks = approvals.of(s['id']),
      agents = [dict(a, asks = approvals.of(s['id'], a['id'])) for a in s['agents'].values()],
      timers = timers.listing(now, s['timers'], extra)))
  return dict(sessions = out, archived = arch, mine = sorted(remote.mine))


def text_of(c):
  'A message content\'s text: a string, or its text blocks\'.'
  if isinstance(c, str): return c
  return '\n'.join(b.get('text', '') if isinstance(b, dict) else str(b) for b in c or [])


def context(r, *parts):
  'What the agent was given besides the messages: [name, text] parts.'
  return dict(type = 'context', t = r.get('timestamp'), parts = trim([list(p) for p in parts], 200000))


def records(data):
  for line in data.splitlines():
    try: r = json.loads(line)
    except ValueError: continue
    if r.get('type') == 'system' and r.get('subtype') == 'local_command':
      # A slash command's output, shown as part of the user's command
      yield dict(type = 'user', t = r.get('timestamp'), message = dict(content = r.get('content', '')))
    elif r.get('type') == 'attachment' and (r.get('attachment') or {}).get('type') == 'queued_command':
      # A message sent during a turn: the CLI adds it to a tool result, with no user record
      yield dict(type = 'user', t = r.get('timestamp'), message = dict(content = trim(r['attachment'].get('prompt', ''), 20000)))
    elif r.get('type') == 'api-request-shape':  # written when the system prompt or tools change
      sh = r.get('shape') or {}
      tools = '\n\n'.join(f"{t.get('name')}: {t.get('description', '')}" for t in sh.get('tools') or [])
      yield context(r, ['System prompt', '\n\n'.join(b.get('text', '') for b in sh.get('system') or [])],
        [f"Tools ({len(sh.get('tools') or [])})", tools])
    elif r.get('type') == 'attachment' and r.get('rendered'):  # context Claude Code adds to a turn
      yield context(r, [(r.get('attachment') or {}).get('type', '').replace('_', ' '),
        '\n'.join(text_of(x.get('content')) for x in r['rendered'] if isinstance(x, dict))])
    elif r.get('type') in ('user', 'assistant'):
      out = dict(type = r['type'], t = r.get('timestamp'), uuid = r.get('uuid'),
        message = trim(r.get('message'), 20000))
      # meta: text Claude Code adds (scheduled prompts, other sessions' messages); compact: the summary
      if r.get('isMeta'): out['meta'] = True
      if r.get('isCompactSummary'): out['compact'] = True
      res = r.get('toolUseResult')
      if isinstance(res, dict) and 'answers' in res:  # AskUserQuestion's answers
        out['ask'] = dict(answers = res['answers'], annotations = res.get('annotations'))
      yield out


indexes, indexing = {}, threading.Lock()  # transcript path -> [bytes indexed, offsets]

def index(path):
  'The offsets of a transcript\'s records (each line has at most one), extended as it grows.'
  size = os.path.getsize(path)
  with indexing:
    x = indexes.get(path)
    if not x or size < x[0]: x = indexes[path] = [0, []]  # new, or rewritten
    if x[0] < size:
      with open(path, 'rb') as f:
        f.seek(x[0])
        data = f.read(size - x[0])
      at = x[0]
      for line in data[:data.rfind(b'\n') + 1].split(b'\n')[:-1]:  # whole lines
        if next(records(line), None): x[1].append(at)
        at += len(line) + 1
      x[0] = at
    return x[1]


def read_log(path, first, n = 200):
  '''Records first to first + n of a transcript, by index; first < 0: the
  last n.  total: how many it has; size: its bytes.'''
  path = os.path.realpath(path)
  if not path.startswith((PROJECTS + '/', ARCHIVE + '/')) or not path.endswith('.jsonl'): return
  offs = index(path)
  total = len(offs)
  first = max(0, total - n) if first < 0 else min(first, total)
  lines = []
  with open(path, 'rb') as f:
    for o in offs[first:first + n]:
      f.seek(o)
      lines += records(f.readline())
    size = os.fstat(f.fileno()).st_size
  return dict(total = total, first = first, size = size, lines = lines)
