'''Drive sessions with the Claude Agent SDK.

One long-lived SDK client per session, from its first turn until jmpdsk
exits or the session is archived, on an asyncio loop in its own thread:
background agents and timers live in its process, and turns the session
starts by itself (an agent finished, a timer fired) stream like any other.
runs holds what the page sees of each session this server drove: running,
what the turn does now, the text streamed so far, open questions or tool
approvals, the last error and the message queue.  Messages go out one at a
time, when the session is idle, and are delivered once the transcript has
them.  The queue survives restarts in QUEUE.  Each session runs on one
account (key.py), kept in ACCOUNTS, with its own model, effort and mode,
kept in SETTINGS.  Agents start sessions too (spawn,
jmpdsk session new) and wait for their replies.  A session forks just
before one of its messages (branch), the original kept or archived.'''
import asyncio, collections, glob, json, os, shutil, threading, time, uuid
from . import key, limits, login, sessions
from ... import approvals, guide
from ...core import bump, cond, read_json, trim

loop = None
runs, clients, tasks, waits, infos, mine = {}, {}, {}, {}, {}, set()  # infos: (cwd, account) -> (time, CLI server info)
accounts, settings = {}, {}  # session id -> account; -> {model, effort, mode}
replies, spawns = {}, {}  # session id -> its last reply; spawn ask id -> new()'s answer
sent = {}  # qid -> transcript size when the message went out
RECENT = 180  # a session active this recently may be open elsewhere
INFO_TTL = 600  # the CLI's first answer after an update may be out of date
QUEUE = os.path.expanduser('~/.cache/jmpdsk/queue.json')
APPROVED = os.path.expanduser('~/.cache/jmpdsk/approved.log')  # what bypassPermissions approved


def enable():
  global loop
  import claude_agent_sdk, warnings
  # AskUserQuestion still reaches can_use_tool in bypassPermissions mode
  warnings.filterwarnings('ignore', category = claude_agent_sdk.types.CanUseToolShadowedWarning)
  loop = asyncio.new_event_loop()
  threading.Thread(target = loop.run_forever, daemon = True).start()


def changed(also_agents = False):
  'Wake the remote SSE stream, and the agents state too if asked.  Hold cond.'
  bump('remote', *(['agents'] if also_agents else []))


def find_transcript(sid):
  found = glob.glob(sessions.PROJECTS + '/*/' + sid + '.jsonl')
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
SETTINGS = os.path.join(os.path.dirname(QUEUE), 'settings.json')
OPTS = 'model', 'effort', 'mode'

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


def settings_of(sid, q = None):
  '''The model, effort and mode of a session: q's if given, else its own,
  else those its first message brings, kept from now on.'''
  if q is not None and (q or sid not in settings):
    settings[sid] = {k: q[k] for k in OPTS if q.get(k)}
    write(SETTINGS, settings)
  return settings.get(sid, {})


def said(prompt, rec):
  'Is transcript record rec the user saying prompt?'
  p, c = trim(prompt, 20000).strip(), rec['message'].get('content')
  texts = [c] if isinstance(c, str) else [b.get('text', '') for b in c or [] if b.get('type') == 'text']
  # A slash command is recorded as its name in tags
  return any(t.strip() == p or p.startswith('/') and
    f'<command-name>{p.split()[0]}</command-name>' in t for t in texts)


def check(sid):
  'Messages that went out are delivered once the transcript has them.  Hold cond.'
  out = [m for m in run(sid)['queue'] if m['state'] in ('sending', 'failed')]
  s = sessions.sessions.get(sid)
  if not out or not s: return
  try:
    with open(s['path'] if os.path.exists(s['path']) else find_transcript(sid) or '', 'rb') as f:
      f.seek(min(sent.get(m['qid'], 0) for m in out))
      data = f.read()
  except OSError: return
  recs = [r for r in sessions.records(data) if r['type'] == 'user' and not r.get('meta')]
  for m in out:
    r = next((r for r in recs if m['created'] - 5 < (sessions.epoch(r['t']) or 0) and said(m['prompt'], r)), None)
    if r:
      recs.remove(r)
      sent.pop(m['qid'], None)
      m.update(state = 'delivered', error = None)


async def can_use_tool(sid, tool, inp, ctx):
  '''AskUserQuestion and tool approvals wait, without a timeout, for the page.  In
  bypassPermissions, what Claude Code still asks about (e.g. paths under ~/.claude) is
  approved here and logged.'''
  from claude_agent_sdk import PermissionResultAllow, PermissionResultDeny
  if tool != 'AskUserQuestion' and clients.get(sid) and \
      clients[sid].opts.get('permission_mode') == 'bypassPermissions':
    with open(APPROVED, 'a') as f:
      f.write(json.dumps(dict(t = time.time(), session = sid, agent = ctx.agent_id, tool = tool, input = inp)) + '\n')
    return PermissionResultAllow(updated_input = inp)
  fut = asyncio.get_running_loop().create_future()
  def resolve(allow, x):  # the answer, from any thread; None: dropped, x why
    # A cancelled callback sends the CLI no answer: it would wait for ever
    r = PermissionResultDeny(message = 'Approval withdrawn: ' + x) if allow is None else \
      PermissionResultAllow(updated_input = x or inp) if allow else PermissionResultDeny(message = x)
    loop.call_soon_threadsafe(lambda: fut.done() or fut.set_result(r))
  with cond: aid = approvals.add(sid, sessions.agent_of(sid, ctx.agent_id), tool, inp, ctx.title or '',
    ctx.tool_use_id, resolve)
  waits[aid] = fut, sid, ctx.agent_id
  try: return await fut
  finally:
    waits.pop(aid, None)
    with cond: approvals.cancel(lambda a, _: a['id'] == aid, 'its request ended')


def doing(r, kind, **tool):
  'What the turn does now: thinking, writing or a tool call.  Hold cond.'
  a = r['activity']
  same = a and a['kind'] == kind and a.get('name') == tool.get('name')
  r['activity'] = dict(kind = kind, since = a['since'] if same else time.time(), **tool)


def on_message(sid, r, m):
  from claude_agent_sdk import AssistantMessage, ResultMessage, StreamEvent, SystemMessage, TaskNotificationMessage, \
    TaskUpdatedMessage, TextBlock, ToolUseBlock, UserMessage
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
      s = sessions.sessions.get(sid)
      if s:
        s['last'] = time.time()
        if not os.path.exists(s['path']): s['path'] = find_transcript(sid) or s['path']
      changed(True)
  elif isinstance(m, ResultMessage) and m.is_error:
    with cond:
      r['error'] = 'Stopped.' if r.get('stopping') else '\n'.join(m.errors or []) or m.result or m.subtype
      if m.api_error_status: r['error'] += f' (HTTP {m.api_error_status})'
  elif isinstance(m, (TaskUpdatedMessage, TaskNotificationMessage)) and m.status in ('killed', 'stopped'):
    with cond:  # a background agent stopped (stop_agent, TaskStop): no SubagentStop follows
      a = sessions.sessions.get(sid, {}).get('agents', {}).get(m.task_id)
      if a and not a['finished']:
        a['stopped'], a['busy'] = True, None
        changed(True)
  elif isinstance(m, SystemMessage) and m.subtype == 'session_title_changed':  # /rename
    with cond:
      s = sessions.sessions.get(sid)
      if s and m.data.get('title'):
        s['title'] = m.data['title']
        changed(True)


async def connect(sid, opts, account, env):
  'One long-lived client per session: background agents and timers live in it.'
  from claude_agent_sdk import ClaudeAgentOptions, ClaudeSDKClient
  stderr = collections.deque(maxlen = 40)
  # Sessions jmpdsk starts get the agent guide (AGENTS.md) after Claude Code's own prompt
  prompt = dict(type = 'preset', preset = 'claude_code', append = guide.text())
  # A message over max_buffer_size (1 MB by default, e.g. screenshots read in one turn) ends
  # the session's stream
  c = ClaudeSDKClient(ClaudeAgentOptions(**opts, env = env, include_partial_messages = True,
    max_buffer_size = 64 << 20, system_prompt = prompt, stderr = stderr.append, can_use_tool = lambda *a: can_use_tool(sid, *a)))
  await c.connect()
  c.stderr, c.opts, c.env = stderr, opts, env
  info = await c.get_server_info()
  if info: infos[opts['cwd'], account] = time.time(), info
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
          if sid in sessions.sessions: sessions.sessions[sid]['state'] = 'working'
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
            changed(True)  # the log has it now: the page reads it again
  except Exception as e:
    run(sid)['error'] = f'{type(e).__name__}: {e}' + ''.join('\n' + l for l in c.stderr)
  finally:
    if tasks.get(sid) is asyncio.current_task(): tasks.pop(sid)
    # disconnect() took it out on purpose: no turn ended
    if clients.get(sid) is c:
      clients.pop(sid)
      done(sid)
      # Stop the CLI: left running, it goes on with the turn beside the next
      # message's resumed one
      try: await c.disconnect()
      except Exception: pass


def done(sid):
  '''A turn ended; the client stays connected.  A message sent that the
  transcript lacks failed.  The next one goes out.'''
  # The main thread's asks end with its turn; background agents' still wait
  for fut, s, agent in list(waits.values()):
    if s == sid and not agent and not fut.done(): loop.call_soon(fut.cancel)
  with cond:
    r = run(sid)
    r.update(running = False, partial = '', stopping = False, activity = None)
    if account_of(sid) == 'subscription': login.result(r['error'])
    s = sessions.sessions.get(sid)
    if s:
      s['path'] = find_transcript(sid) or s['path']
      s['state'], s['last'] = 'idle', time.time()
      s['title'] = s['title'] or sessions.tail_info(s['path'])['title']
      s.update(sessions.context_of(s['path']))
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
      try: sent[m['qid']] = os.path.getsize(sessions.sessions[sid]['path'])
      except (OSError, KeyError): sent[m['qid']] = 0
      asyncio.run_coroutine_threadsafe(steer(sid, c, m), loop)
    return changed()
  m = next((m for m in r['queue'] if m['state'] != 'delivered'), None)
  if not m or m['state'] != 'queued' or r['running']: return
  s = sessions.sessions[sid]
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
  'Queue again what was not delivered before a restart.  After sessions.seed().'
  mine.update(read_json(MINE) or [])
  accounts.update(read_json(ACCOUNTS))
  settings.update(read_json(SETTINGS))
  with cond:
    # Owned sessions stay listed, however old
    for sid in mine:
      path = find_transcript(sid)
      if sid not in sessions.sessions and path:
        s = sessions.session(sid, path, os.path.getmtime(path))
        s.update(started = sessions.first_time(path) or s['last'], state = 'ended',
          **sessions.context_of(path))
      if sid in sessions.sessions: sessions.sessions[sid]['keep'] = True
    for sid, q in read_json(QUEUE).items():
      if sid not in sessions.sessions:  # new, or older than a day
        cwd = q[0]['opts']['cwd']
        s = sessions.session(sid, find_transcript(sid) or path_for(cwd, sid), time.time())
        s.update(cwd = cwd, repo = sessions.repo_of(cwd), keep = True)
      r = run(sid)
      r['queue'] = q
      check(sid)
      r['queue'] = [m for m in q if m['state'] != 'delivered']
      for m in r['queue']: m.update(state = 'queued', error = None)
      pump(sid)
    save()
    changed(True)


def turn_options(sid, cwd):
  'Hold cond.'
  q = settings_of(sid)
  o = dict(cwd = cwd, model = q.get('model'), effort = q.get('effort'),
    permission_mode = q.get('mode') or 'bypassPermissions')
  return {k: v for k, v in o.items() if v}


def send(q):
  sid, prompt = q['id'], q['prompt']
  with cond:
    s = sessions.sessions.get(sid)
    if not s or not os.path.isdir(s['cwd']): return 404, dict(error = 'Unknown session')
    try: written = os.path.getmtime(s['path'])
    except OSError: written = 0
    if sid not in mine and not q.get('force') and time.time() - RECENT < max(s['last'], written):
      return 409, dict(warn = 'recent')
    if sid not in settings: settings_of(sid, {k: q.get(k) for k in OPTS})
    return enqueue(sid, prompt, turn_options(sid, s['cwd']))


def slug(cwd):
  # Claude Code names the project folder after the directory
  return ''.join(c if c.isalnum() else '-' for c in cwd)


def path_for(cwd, sid): return os.path.join(sessions.PROJECTS, slug(cwd), sid + '.jsonl')


def new(q):
  cwd = os.path.realpath(os.path.expanduser(q['cwd']))
  if not os.path.isdir(cwd): return 400, dict(error = 'No such directory')
  if q.get('account') not in (None, *key.ACCOUNTS): return 400, dict(error = 'No such account')
  sid = str(uuid.uuid4())
  with cond:
    account_of(sid, q.get('account'))
    settings_of(sid, {k: q.get(k) for k in OPTS})
    s = sessions.session(sid, path_for(cwd, sid), time.time())
    s.update(cwd = cwd, repo = sessions.repo_of(cwd), keep = True)
    if q.get('prompt'): return enqueue(sid, q['prompt'], turn_options(sid, cwd))
    own(sid)
    changed(True)
    return 200, dict(id = sid)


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
    if sid not in sessions.sessions: return dict(error = 'Unknown session')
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
  for fut, s, _ in list(waits.values()):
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


def stop_agent(q):
  'Stop background agent q["agent"] of a session this server drives.  Its task id is its agent id.'
  with cond:
    c, a = clients.get(q['id']), sessions.sessions.get(q['id'], {}).get('agents', {}).get(q.get('agent'))
    if not c or not a or a['finished'] or a.get('stopped'): return 404, dict(error = 'Not running')
  try: asyncio.run_coroutine_threadsafe(c.stop_task(q['agent']), loop).result(10)
  except Exception as e: return 500, dict(error = f'{type(e).__name__}: {e}')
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
    s = sessions.sessions.get(sid)
    if not s: return 404, dict(error = 'Unknown session')
    if not os.path.exists(s['path']):  # never written: nothing to keep
      del sessions.sessions[sid]
      runs.pop(sid, None)
      save()
      changed(True)
      return 200, {}
    path = os.path.realpath(s['path'])
    if not path.startswith(sessions.PROJECTS + '/'): return 400, dict(error = 'Not in ~/.claude/projects')
    move(path, os.path.join(sessions.ARCHIVE, os.path.relpath(path, sessions.PROJECTS)))
    del sessions.sessions[sid]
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
    if sid not in sessions.sessions: return 404, dict(error = 'Unknown session')
    account_of(sid, q['account'])
    changed(True)
  return 200, {}


def set_settings(q):
  'A session\'s model, effort and mode; a new effort restarts its client at the next turn.'
  with cond:
    if q['id'] not in sessions.sessions: return 404, dict(error = 'Unknown session')
    settings_of(q['id'], {k: q.get(k) for k in OPTS})
    changed(True)
  return 200, {}


# What the SDK's fork_session counts as transcript entries
FORKED = 'user', 'assistant', 'attachment', 'system', 'progress'

def branch(q):
  '''A new session: session q["id"] up to just before its message q["at"],
  on the same account and settings; with q["rewind"] the original is
  archived.  {id, prompt}: the new session and the message's text, to edit
  and send again.'''
  from claude_agent_sdk import fork_session
  sid, at = q['id'], q['at']
  with cond: s = sessions.sessions.get(sid)
  if not s: return 404, dict(error = 'Unknown session')
  if q.get('rewind') and runs.get(sid, {}).get('running'): return 409, dict(error = 'A turn is running')
  prev = text = None
  with open(s['path'], 'rb') as f:
    for line in f:
      try: r = json.loads(line)
      except ValueError: continue
      if r.get('uuid') == at:
        c = r['message'].get('content')
        text = c if isinstance(c, str) else '\n'.join(b.get('text', '') for b in c if b.get('type') == 'text')
        break
      if r.get('type') in FORKED and r.get('uuid') and not r.get('isSidechain'): prev = r['uuid']
  if text is None: return 404, dict(error = 'No such message')
  title = s.get('title') if q.get('rewind') else None
  new_id = fork_session(sid, s['cwd'], prev, title).session_id if prev else str(uuid.uuid4())
  with cond:
    account_of(new_id, accounts.get(sid))
    settings_of(new_id, settings.get(sid, {}))
    n = sessions.session(new_id, os.path.join(os.path.dirname(s['path']), new_id + '.jsonl'), time.time())
    n.update(cwd = s['cwd'], repo = s.get('repo'), keep = True)
    own(new_id)
    changed(True)
  if q.get('rewind'): archive(dict(id = sid))
  return 200, dict(id = new_id, prompt = text)


def archived(sid): return next((a for a in sessions.archived() if a['id'] == sid), None)


def restore(q):
  sid = q['id']
  with cond:
    a = archived(sid)
    if not a: return 404, dict(error = 'Not archived')
    path = os.path.join(sessions.PROJECTS, os.path.relpath(a['path'], sessions.ARCHIVE))
    if os.path.exists(path) or os.path.exists(path[:-6]):
      return 409, dict(error = 'The original path exists')
    move(a['path'], path)
    own(sid)  # listed after a restart however old
    sessions.archive_info.pop(a['path'], None)
    s = sessions.session(sid, path, a['last'])
    s.update(started = a['started'], state = 'ended', keep = True, **sessions.context_of(path))
    changed(True)
  return 200, {}


def delete(q):
  'Delete an archived session for good: its transcript and its folder (subagents etc.).'
  with cond:
    a = archived(q['id'])
    if not a: return 404, dict(error = 'Not archived')
    os.remove(a['path'])
    if os.path.isdir(a['path'][:-6]): shutil.rmtree(a['path'][:-6])
    sessions.archive_info.pop(a['path'], None)
    changed(True)
  return 200, {}


def cached(account, cwd = None):
  "The account's newest server info, of cwd if given; None when there is none or it is too old."
  l = [v for (d, a), v in list(infos.items()) if a == account and cwd in (None, d)]
  at, i = max(l, key = lambda v: v[0], default = (0, None))
  return i if time.time() - at < INFO_TTL else None


def info(cwd):
  '''The CLI's server info for a directory (commands, models), without a model
  call.  JMPDSK_PROBE keeps `jmpdsk hook` from listing the probe as a session.'''
  account = key.default()
  i = cached(account, cwd)
  if i is None:
    env = key.env(account)
    async def fetch():
      from claude_agent_sdk import ClaudeAgentOptions, ClaudeSDKClient
      c = ClaudeSDKClient(ClaudeAgentOptions(cwd = cwd, env = dict(env, JMPDSK_PROBE = '1')))
      try:
        await c.connect()
        return await c.get_server_info() or {}
      finally: await c.disconnect()
    i = asyncio.run_coroutine_threadsafe(fetch(), loop).result(30)
    infos[cwd, account] = time.time(), i
  return i


def slash_commands(cwd):
  return [dict(name = c['name'], description = c.get('description', ''),
    hint = c.get('argumentHint', '')) for c in info(cwd).get('commands', [])]


def models(cwd):
  'The models the CLI offers: alias or id, version, name, description, effort levels.'
  return [dict(value = m['value'], model = m.get('resolvedModel', ''), name = m.get('displayName', ''),
    description = m.get('description', ''), efforts = m.get('supportedEffortLevels', []))
    for m in (cached(key.default()) or info(cwd)).get('models', [])]


POST = dict(send = send, new = new, cancel = cancel, retry = retry, answer = answer,
  stop = stop, stop_agent = stop_agent, archive = archive, restore = restore, delete = delete,
  account = account, spawn = spawn, settings = set_settings, branch = branch)
GET = dict(spawned = spawned, wait = wait)
