'''Remote mode (--remote): drive sessions with the Claude Agent SDK.

One long-lived SDK client per session, from its first turn until jmpdsk
exits or the session is archived, on an asyncio loop in its own thread:
background agents and timers live in its process, and turns the session
starts by itself (an agent finished, a timer fired) stream like any other.
runs holds what the page sees of each session this server drove: running,
what the turn does now, the text streamed so far, open questions or tool
approvals, the last error and the message queue.  Messages go out one at a
time, when the session is idle, and are delivered once the transcript has
them.  The queue survives restarts in QUEUE.  Each session runs on one
account (key.py), kept in ACCOUNTS.  Agents start sessions too (spawn,
jmpdsk session new) and wait for their replies.'''
import asyncio, collections, glob, json, os, threading, time, uuid
from . import agents, key, limits
from ... import approvals, guide
from ...core import bump, cond, read_json, trim

enabled = False
loop = None
runs, clients, tasks, waits, infos, mine = {}, {}, {}, {}, {}, set()  # infos: (cwd, account) -> CLI server info
accounts = {}  # session id -> account
replies, spawns = {}, {}  # session id -> its last reply; spawn ask id -> new()'s answer
sent = {}  # qid -> transcript size when the message went out
RECENT = 180  # a session active this recently may be open elsewhere
QUEUE = os.path.expanduser('~/.cache/jmpdsk/queue.json')


def enable():
  global enabled, loop
  import claude_agent_sdk, warnings
  # AskUserQuestion still reaches can_use_tool in bypassPermissions mode
  warnings.filterwarnings('ignore', category = claude_agent_sdk.types.CanUseToolShadowedWarning)
  enabled, loop = True, asyncio.new_event_loop()
  threading.Thread(target = loop.run_forever, daemon = True).start()


def changed(also_agents = False):
  'Wake the remote SSE stream, and the agents state too if asked.  Hold cond.'
  bump('remote', *(['agents'] if also_agents else []))


def find_transcript(sid):
  found = glob.glob(agents.PROJECTS + '/*/' + sid + '.jsonl')
  return found[0] if found else None


def run(sid):
  'The page state of a session.'
  return runs.setdefault(sid, dict(running = False, partial = '', error = None,
    stopping = False, activity = None, queue = []))


def write(path, v):
  os.makedirs(os.path.dirname(path), exist_ok = True)
  with open(path + '.tmp', 'w') as f: json.dump(v, f)
  os.replace(path + '.tmp', path)


def save():
  'Write the queues.  Hold cond.'
  write(QUEUE, {sid: r['queue'] for sid, r in runs.items() if r['queue']})


MINE = os.path.join(os.path.dirname(QUEUE), 'mine.json')
ACCOUNTS = os.path.join(os.path.dirname(QUEUE), 'accounts.json')

def own(sid):
  'Sessions this server drove, kept across restarts: no "open elsewhere" warning for them.'
  if sid in mine: return
  mine.add(sid)
  write(MINE, sorted(mine))


def account_of(sid, account = None):
  'The account of a session: account if given, else its own, else the default, kept from now on.'
  if account or sid not in accounts:
    accounts[sid] = account or key.default()
    write(ACCOUNTS, accounts)
  return accounts[sid]


def said(prompt, rec):
  'Is transcript record rec the user saying prompt?'
  p, c = trim(prompt, 20000).strip(), rec['message'].get('content')
  texts = [c] if isinstance(c, str) else [b.get('text', '') for b in c or [] if b.get('type') == 'text']
  # A slash command is recorded as its name in tags
  return any(t.strip() == p or p.startswith('/') and
    f'<command-name>{p.split()[0]}</command-name>' in t for t in texts)


def steered(data):
  'Messages sent during a turn: the CLI records them as queued_command attachments.'
  out = []
  for line in data.splitlines():
    if b'queued_command' not in line: continue
    try: r = json.loads(line)
    except ValueError: continue
    a = r.get('attachment') or {}
    if r.get('type') == 'attachment' and a.get('type') == 'queued_command':
      out.append(dict(type = 'user', t = r.get('timestamp'), message = dict(content = a.get('prompt', ''))))
  return out


def check(sid):
  'Messages that went out are delivered once the transcript has them.  Hold cond.'
  out = [m for m in run(sid)['queue'] if m['state'] in ('sending', 'failed')]
  s = agents.sessions.get(sid)
  if not out or not s: return
  try:
    with open(s['path'] if os.path.exists(s['path']) else find_transcript(sid) or '', 'rb') as f:
      f.seek(min(sent.get(m['qid'], 0) for m in out))
      data = f.read()
  except OSError: return
  recs = [r for r in agents.records(data) if r['type'] == 'user'] + steered(data)
  for m in out:
    r = next((r for r in recs if m['created'] - 5 < (agents.epoch(r['t']) or 0) and said(m['prompt'], r)), None)
    if r:
      recs.remove(r)
      sent.pop(m['qid'], None)
      m.update(state = 'delivered', error = None)


async def can_use_tool(sid, tool, inp, ctx):
  'AskUserQuestion and tool approvals wait, without a timeout, for the page.'
  from claude_agent_sdk import PermissionResultAllow, PermissionResultDeny
  fut = asyncio.get_running_loop().create_future()
  def resolve(allow, x):  # the answer, from any thread; None: cancelled
    r = None if allow is None else PermissionResultAllow(updated_input = x or inp) if allow else \
      PermissionResultDeny(message = x)
    loop.call_soon_threadsafe(lambda: fut.done() or (fut.set_result(r) if r else fut.cancel()))
  with cond: aid = approvals.add(sid, agents.agent_of(sid, ctx.agent_id), tool, inp, ctx.title or '',
    ctx.tool_use_id, resolve)
  waits[aid] = fut, sid
  try: return await fut
  finally:
    waits.pop(aid, None)
    with cond: approvals.cancel(lambda a, _: a['id'] == aid)


def doing(r, kind, **tool):
  'What the turn does now: thinking, writing or a tool call.  Hold cond.'
  a = r['activity']
  same = a and a['kind'] == kind and a.get('name') == tool.get('name')
  r['activity'] = dict(kind = kind, since = a['since'] if same else time.time(), **tool)


def on_message(sid, r, m):
  from claude_agent_sdk import AssistantMessage, ResultMessage, StreamEvent, TextBlock, ToolUseBlock, UserMessage
  if isinstance(m, StreamEvent):
    e, t = m.event, m.event.get('type')
    if m.parent_tool_use_id: return
    with cond:
      if t == 'message_start':
        r['partial'] = ''
        doing(r, 'thinking')
        check(sid)
      elif t == 'content_block_start':
        b = e['content_block']
        if b['type'] in ('tool_use', 'server_tool_use'): doing(r, 'tool', name = b['name'], input = {})
        else: doing(r, 'writing' if b['type'] == 'text' else 'thinking')
      elif t == 'content_block_delta' and e['delta'].get('type') == 'text_delta':
        r['partial'] += e['delta'].get('text', '')
      else: return
      changed()
  elif isinstance(m, (AssistantMessage, UserMessage)):
    # The transcript has it now; the page reads it from there
    with cond:
      if not m.parent_tool_use_id:
        if isinstance(m, AssistantMessage):
          r['partial'] = ''
          for b in m.content:
            if isinstance(b, ToolUseBlock): doing(r, 'tool', name = b.name, input = trim(b.input))
          text = ''.join(b.text for b in m.content if isinstance(b, TextBlock))
          if text: replies[sid] = text
        elif isinstance(m.content, list): doing(r, 'thinking')  # tool results went back
        check(sid)
      s = agents.sessions.get(sid)
      if s:
        s['last'] = time.time()
        if not os.path.exists(s['path']): s['path'] = find_transcript(sid) or s['path']
      changed(True)
  elif isinstance(m, ResultMessage) and m.is_error:
    with cond:
      r['error'] = 'Stopped.' if r.get('stopping') else '\n'.join(m.errors or []) or m.result or m.subtype
      if m.api_error_status: r['error'] += f' (HTTP {m.api_error_status})'


async def connect(sid, opts, account, env):
  'One long-lived client per session: background agents and timers live in it.'
  from claude_agent_sdk import ClaudeAgentOptions, ClaudeSDKClient
  stderr = collections.deque(maxlen = 40)
  # Sessions jmpdsk starts get the agent guide (AGENTS.md) after Claude Code's own prompt
  prompt = dict(type = 'preset', preset = 'claude_code', append = guide.text())
  c = ClaudeSDKClient(ClaudeAgentOptions(**opts, env = env, include_partial_messages = True,
    system_prompt = prompt, stderr = stderr.append, can_use_tool = lambda *a: can_use_tool(sid, *a)))
  await c.connect()
  c.stderr, c.opts, c.env = stderr, opts, env
  info = await c.get_server_info()
  if info: infos[opts['cwd'], account] = info
  clients[sid] = c
  tasks[sid] = asyncio.ensure_future(read(sid, c))
  return c


async def read(sid, c):
  'Every message the session sends, including turns it starts by itself.'
  from claude_agent_sdk import AssistantMessage, ResultMessage, StreamEvent
  try:
    async for m in c.receive_messages():
      r = run(sid)
      # System messages also follow a result; only model output starts a turn
      if isinstance(m, (AssistantMessage, StreamEvent)) and not r['running']:
        with cond:  # A turn the session started itself (agent done, timer)
          r.update(running = True, started = time.time(), error = None)
          if sid in agents.sessions: agents.sessions[sid]['state'] = 'working'
          changed(True)
      on_message(sid, r, m)
      if isinstance(m, ResultMessage):
        for model, u in (m.model_usage or {}).items(): limits.learn(model, u.get('contextWindow'))
        done(sid)
      elif any(q['state'] == 'sending' for q in r['queue']):
        with cond:
          check(sid)
          if any(q['state'] == 'delivered' for q in r['queue']):
            r['queue'] = [q for q in r['queue'] if q['state'] != 'delivered']
            save()
            changed()
  except Exception as e:
    run(sid)['error'] = f'{type(e).__name__}: {e}' + ''.join('\n' + l for l in c.stderr)
  finally:
    if tasks.get(sid) is asyncio.current_task(): tasks.pop(sid)
    # disconnect() took it out on purpose: no turn ended
    if clients.get(sid) is c:
      clients.pop(sid)
      done(sid)


def done(sid):
  '''A turn ended; the client stays connected.  A message sent that the
  transcript lacks failed.  The next one goes out.'''
  for fut, s in list(waits.values()):
    if s == sid and not fut.done(): loop.call_soon(fut.cancel)
  with cond:
    r = run(sid)
    r.update(running = False, partial = '', stopping = False, activity = None)
    s = agents.sessions.get(sid)
    if s:
      s['path'] = find_transcript(sid) or s['path']
      s['state'], s['last'] = 'idle', time.time()
      s['title'] = s['title'] or agents.tail_info(s['path'])['title']
      s.update(agents.context_of(s['path']))
    check(sid)
    for m in r['queue']:
      # A steering message may only show up in the turn the CLI starts next
      if m['state'] == 'sending' and time.time() - (m.get('steer') or 0) > 120:
        m.update(state = 'failed', error = r['error'] or 'Not in the transcript')
    r['queue'] = [m for m in r['queue'] if m['state'] != 'delivered']
    pump(sid)
    save()
    changed(True)


async def turn(sid, m, opts):
  r = runs[sid]
  try:
    with cond: account = account_of(sid)
    c, env = clients.get(sid), key.env(account)
    if c and (c.opts.get('effort') != opts.get('effort') or c.env != env):
      await disconnect(sid)  # effort and the account's key have no setter: a new client takes them
      c = None
    if not c: c = await connect(sid, opts, account, env)
    else:
      if opts.get('model') and opts['model'] != c.opts.get('model'): await c.set_model(opts['model'])
      if opts.get('permission_mode') != c.opts.get('permission_mode'):
        await c.set_permission_mode(opts['permission_mode'])
      c.opts.update(model = opts.get('model'), permission_mode = opts.get('permission_mode'))
    await c.query(m['prompt'])
  except Exception as e:
    with cond: r['error'] = m['error'] = f'{type(e).__name__}: {e}'
    done(sid)


async def disconnect(sid):
  c, t = clients.pop(sid, None), tasks.pop(sid, None)
  if t: t.cancel()
  if c:
    try: await c.disconnect()
    except Exception: pass


async def steer(sid, c, m):
  try: await c.query(m['prompt'])
  except Exception as e:
    with cond:
      m.update(state = 'failed', error = f'{type(e).__name__}: {e}')
      save()
      changed()


def pump(sid):
  '''Send queued messages: into a running turn at once (steering; the CLI
  reads them at its next step), else the next one starts a turn.  A failed
  one holds the rest.  Hold cond.'''
  r = run(sid)
  c = clients.get(sid)
  if r['running'] and c:
    for m in r['queue']:
      if m['state'] == 'failed': break
      if m['state'] != 'queued': continue
      m.update(state = 'sending', steer = time.time())
      try: sent[m['qid']] = os.path.getsize(agents.sessions[sid]['path'])
      except (OSError, KeyError): sent[m['qid']] = 0
      asyncio.run_coroutine_threadsafe(steer(sid, c, m), loop)
    return changed()
  m = next((m for m in r['queue'] if m['state'] != 'delivered'), None)
  if not m or m['state'] != 'queued' or r['running']: return
  s = agents.sessions[sid]
  s['path'] = find_transcript(sid) or s['path']
  r.update(running = True, started = time.time(), partial = '', error = None,
    stopping = False, activity = dict(kind = 'thinking', since = time.time()))
  m['state'] = 'sending'
  try: sent[m['qid']] = os.path.getsize(s['path'])
  except OSError: sent[m['qid']] = 0
  own(sid)
  s['state'] = 'working'
  # A new session's first message creates it
  opts = dict(m['opts'], **{'resume' if os.path.exists(s['path']) else 'session_id': sid})
  asyncio.run_coroutine_threadsafe(turn(sid, m, opts), loop)
  changed(True)


def enqueue(sid, prompt, opts):
  'Hold cond.'
  m = dict(qid = str(uuid.uuid4()), prompt = prompt, opts = opts, created = time.time(),
    state = 'queued', error = None)
  run(sid)['queue'].append(m)
  own(sid)
  pump(sid)
  save()
  changed()
  return 200, dict(id = sid, qid = m['qid'])


def load():
  'Queue again what was not delivered before a restart.  After agents.seed().'
  mine.update(read_json(MINE) or [])
  accounts.update(read_json(ACCOUNTS))
  with cond:
    for sid, q in read_json(QUEUE).items():
      if sid not in agents.sessions:  # new, or older than a day
        cwd = q[0]['opts']['cwd']
        s = agents.session(sid, find_transcript(sid) or path_for(cwd, sid), time.time())
        s.update(cwd = cwd, repo = agents.repo_of(cwd), keep = True)
      r = run(sid)
      r['queue'] = q
      check(sid)
      r['queue'] = [m for m in q if m['state'] != 'delivered']
      for m in r['queue']: m.update(state = 'queued', error = None)
      pump(sid)
    save()
    changed(True)


def turn_options(q, cwd):
  o = dict(cwd = cwd, model = q.get('model') or None, effort = q.get('effort') or None,
    permission_mode = q.get('mode') or 'bypassPermissions')
  return {k: v for k, v in o.items() if v}


def send(q):
  sid, prompt = q['id'], q['prompt']
  with cond:
    s = agents.sessions.get(sid)
    if not s or not os.path.isdir(s['cwd']): return 404, dict(error = 'Unknown session')
    try: written = os.path.getmtime(s['path'])
    except OSError: written = 0
    if sid not in mine and not q.get('force') and time.time() - RECENT < max(s['last'], written):
      return 409, dict(warn = 'recent')
    return enqueue(sid, prompt, turn_options(q, s['cwd']))


def path_for(cwd, sid):
  # Claude Code names the project folder after the directory
  return os.path.join(agents.PROJECTS, ''.join(c if c.isalnum() else '-' for c in cwd), sid + '.jsonl')


def new(q):
  cwd = os.path.realpath(os.path.expanduser(q['cwd']))
  if not os.path.isdir(cwd): return 400, dict(error = 'No such directory')
  if q.get('account') not in (None, *key.ACCOUNTS): return 400, dict(error = 'No such account')
  sid = str(uuid.uuid4())
  with cond:
    account_of(sid, q.get('account'))
    s = agents.session(sid, path_for(cwd, sid), time.time())
    s.update(cwd = cwd, repo = agents.repo_of(cwd), keep = True)
    return enqueue(sid, q['prompt'], turn_options(q, cwd))


def spawn(q):
  '''A session an agent starts (jmpdsk session new) from session q["parent"].
  On another account than its parent's, the owner approves it first: then
  {ask}, and spawned() has the answer.'''
  parent, cwd = q.get('parent'), os.path.realpath(os.path.expanduser(q['cwd']))
  account = q.get('account') or accounts.get(parent) or key.default()
  if not os.path.isdir(cwd): return 400, dict(error = 'No such directory')
  if account not in key.available(): return 400, dict(error = 'No such account')
  q = dict(q, cwd = cwd, account = account)
  if account == accounts.get(parent): return new(q)
  def resolve(allow, x):  # None: cancelled
    spawns[aid] = new(q) if allow else (403, dict(error = x or 'Cancelled'))
    bump('remote')
  with cond: aid = approvals.add(parent, None, 'Start session', dict(account = account, cwd = cwd,
    prompt = q['prompt']), f'Start a session on {account} in {cwd}', resolve = resolve)
  return 200, dict(ask = aid)


def spawned(q):
  'The answer to a spawn ask: {} until the owner answers, else after POLL s; then new()\'s.'
  aid = q['ask']
  with cond:
    cond.wait_for(lambda: aid in spawns or aid not in approvals.pending, approvals.POLL)
    if aid in spawns: return spawns.pop(aid)[1]
    return {} if aid in approvals.pending else dict(error = 'No such request')


def wait(q):
  '''A session's running, last reply and error, once its turn and queue are
  done, else after POLL s.'''
  sid, r = q['id'], run(q['id'])
  busy = lambda: r['running'] or any(m['state'] in ('queued', 'sending') for m in r['queue'])
  with cond:
    if sid not in agents.sessions: return dict(error = 'Unknown session')
    cond.wait_for(lambda: not busy(), approvals.POLL)
    return dict(running = bool(busy()), reply = replies.get(sid, ''), error = r['error'])


def queued(q, *states):
  'The message q names, if in one of states.  Hold cond.'
  return next((m for m in runs.get(q['id'], {}).get('queue', [])
    if m['qid'] == q['qid'] and m['state'] in states), None)


def cancel(q):
  with cond:
    m = queued(q, 'queued', 'failed')
    if not m: return 404, dict(error = 'Not queued')
    runs[q['id']]['queue'].remove(m)
    pump(q['id'])
    save()
    changed()
  return 200, {}


def retry(q):
  with cond:
    m = queued(q, 'failed')
    if not m: return 404, dict(error = 'Not failed')
    m.update(state = 'queued', error = None)
    pump(q['id'])
    save()
    changed()
  return 200, {}


def answer(q):
  'The old answer action: one of the session\'s asks, answered as /_approvals/answer does.'
  with cond: a = approvals.pending.get(q['ask'])
  if not a or a['session'] != q['id']: return 404, dict(error = 'No such question')
  return approvals.answer(dict(q, id = q['ask']))


async def interrupt(sid):
  'Interrupt the turn; the client and its background agents stay.'
  from claude_agent_sdk import PermissionResultDeny
  c = clients.get(sid)
  if not c: return
  for fut, s in list(waits.values()):
    if s == sid and not fut.done():
      fut.set_result(PermissionResultDeny(message = 'Stopped by the user.', interrupt = True))
  try: await asyncio.wait_for(c.interrupt(), 5)
  except Exception: pass


def stop(q):
  with cond:
    if not runs.get(q['id'], {}).get('running'): return 404, dict(error = 'Not running')
    runs[q['id']]['stopping'] = True
  asyncio.run_coroutine_threadsafe(interrupt(q['id']), loop)
  return 200, {}


def move(src, dst):
  'Move a session .jsonl and its folder; never overwrite.'
  pairs = [(src, dst)] + ([(src[:-6], dst[:-6])] if os.path.isdir(src[:-6]) else [])
  if any(os.path.exists(d) for _, d in pairs): raise FileExistsError(dst)
  os.makedirs(os.path.dirname(dst), exist_ok = True)
  for s, d in pairs: os.rename(s, d)


def archive(q):
  sid = q['id']
  if runs.get(sid, {}).get('running'): return 409, dict(error = 'A turn is running')
  # Its client (and any background agents in it) ends with the session
  if sid in clients: asyncio.run_coroutine_threadsafe(disconnect(sid), loop).result(15)
  with cond:
    s = agents.sessions.get(sid)
    if not s: return 404, dict(error = 'Unknown session')
    if not os.path.exists(s['path']):  # never written: nothing to keep
      del agents.sessions[sid]
      runs.pop(sid, None)
      save()
      changed(True)
      return 200, {}
    path = os.path.realpath(s['path'])
    if not path.startswith(agents.PROJECTS + '/'): return 400, dict(error = 'Not in ~/.claude/projects')
    move(path, os.path.join(agents.ARCHIVE, os.path.relpath(path, agents.PROJECTS)))
    del agents.sessions[sid]
    runs.pop(sid, None)
    save()
    changed(True)
  return 200, {}


def account(q):
  '''Move a session to another account.  Its client ends now, with its
  background agents and timers; the next turn starts one on the new account.'''
  sid = q['id']
  if q['account'] not in key.ACCOUNTS: return 400, dict(error = 'No such account')
  if accounts.get(sid) == q['account']: return 200, {}
  if runs.get(sid, {}).get('running'): return 409, dict(error = 'A turn is running')
  if sid in clients: asyncio.run_coroutine_threadsafe(disconnect(sid), loop).result(15)
  with cond:
    if sid not in agents.sessions: return 404, dict(error = 'Unknown session')
    account_of(sid, q['account'])
    changed(True)
  return 200, {}


def restore(q):
  sid = q['id']
  with cond:
    a = next((a for a in agents.archived() if a['id'] == sid), None)
    if not a: return 404, dict(error = 'Not archived')
    path = os.path.join(agents.PROJECTS, os.path.relpath(a['path'], agents.ARCHIVE))
    if os.path.exists(path) or os.path.exists(path[:-6]):
      return 409, dict(error = 'The original path exists')
    move(a['path'], path)
    agents.archive_info.pop(a['path'], None)
    s = agents.session(sid, path, a['last'])
    s.update(started = a['started'], state = 'ended', keep = True, **agents.context_of(path))
    changed(True)
  return 200, {}


def info(cwd):
  '''The CLI's server info for a directory (commands, models), without a model
  call.  JMPDSK_PROBE keeps `jmpdsk hook` from listing the probe as a session.'''
  account = key.default()
  if (cwd, account) not in infos:
    env = key.env(account)
    async def fetch():
      from claude_agent_sdk import ClaudeAgentOptions, ClaudeSDKClient
      c = ClaudeSDKClient(ClaudeAgentOptions(cwd = cwd, env = dict(env, JMPDSK_PROBE = '1')))
      try:
        await c.connect()
        return await c.get_server_info() or {}
      finally: await c.disconnect()
    infos[cwd, account] = asyncio.run_coroutine_threadsafe(fetch(), loop).result(30)
  return infos[cwd, account]


def slash_commands(cwd):
  return [dict(name = c['name'], description = c.get('description', ''),
    hint = c.get('argumentHint', '')) for c in info(cwd).get('commands', [])]


def models(cwd):
  'The models the CLI offers: alias or id, version, name, description, effort levels.'
  return [dict(value = m['value'], model = m.get('resolvedModel', ''), name = m.get('displayName', ''),
    description = m.get('description', ''), efforts = m.get('supportedEffortLevels', []))
    for m in info(cwd).get('models', [])]


POST = dict(send = send, new = new, cancel = cancel, retry = retry, answer = answer,
  stop = stop, archive = archive, restore = restore, account = account, spawn = spawn)
GET = dict(spawned = spawned, wait = wait)
