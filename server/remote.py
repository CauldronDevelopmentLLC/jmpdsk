'''Remote mode (--remote): drive sessions with the Claude Agent SDK.

One long-lived SDK client per session, from its first turn until jmpdesk
exits or the session is archived, on an asyncio loop in its own thread:
background agents and timers live in its process, and turns the session
starts by itself (an agent finished, a timer fired) stream like any other.
runs holds what the page sees of each session this server drove: running,
the text streamed so far, open questions or tool approvals, the last error.'''
import asyncio, collections, glob, json, os, threading, time, uuid
from . import agents, workspace
from .core import bump, cond, trim

enabled = False
loop = None
runs, clients, tasks, waits, commands, mine = {}, {}, {}, {}, {}, set()
RECENT = 180  # a session active this recently may be open elsewhere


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


async def can_use_tool(sid, tool, inp, ctx):
  'AskUserQuestion and tool approvals wait, without a timeout, for the page.'
  aid = ctx.tool_use_id or str(uuid.uuid4())
  fut = asyncio.get_running_loop().create_future()
  waits[aid] = fut, sid, tool, inp
  with cond:
    runs[sid]['asks'][aid] = dict(tool = tool, input = trim(inp, 20000), title = ctx.title or '')
    changed()
  try: return await fut
  finally:
    waits.pop(aid, None)
    with cond:
      runs[sid]['asks'].pop(aid, None)
      changed()


def on_message(sid, r, m):
  from claude_agent_sdk import AssistantMessage, ResultMessage, StreamEvent, UserMessage
  if isinstance(m, StreamEvent):
    e = m.event
    if m.parent_tool_use_id: return
    with cond:
      if e.get('type') == 'message_start': r['partial'] = ''
      elif e.get('type') == 'content_block_delta' and e['delta'].get('type') == 'text_delta':
        r['partial'] += e['delta'].get('text', '')
      else: return
      changed()
  elif isinstance(m, (AssistantMessage, UserMessage)):
    # The transcript has it now; the page reads it from there
    with cond:
      if isinstance(m, AssistantMessage) and not m.parent_tool_use_id: r['partial'] = ''
      s = agents.sessions.get(sid)
      if s:
        s['last'] = time.time()
        if not os.path.exists(s['path']): s['path'] = find_transcript(sid) or s['path']
      changed(True)
  elif isinstance(m, ResultMessage) and m.is_error:
    with cond:
      r['error'] = 'Stopped.' if r.get('stopping') else '\n'.join(m.errors or []) or m.result or m.subtype
      if m.api_error_status: r['error'] += f' (HTTP {m.api_error_status})'


async def connect(sid, opts):
  'One long-lived client per session: background agents and timers live in it.'
  from claude_agent_sdk import ClaudeAgentOptions, ClaudeSDKClient
  stderr = collections.deque(maxlen = 40)
  c = ClaudeSDKClient(ClaudeAgentOptions(**opts, include_partial_messages = True,
    stderr = stderr.append, can_use_tool = lambda *a: can_use_tool(sid, *a)))
  await c.connect()
  c.stderr, c.opts = stderr, opts
  info = await c.get_server_info()
  if info: commands[opts['cwd']] = info.get('commands', [])
  clients[sid] = c
  tasks[sid] = asyncio.ensure_future(read(sid, c))
  return c


async def read(sid, c):
  'Every message the session sends, including turns it starts by itself.'
  from claude_agent_sdk import AssistantMessage, ResultMessage, StreamEvent
  try:
    async for m in c.receive_messages():
      r = runs.setdefault(sid, dict(running = False, partial = '', asks = {}, error = None,
        stopping = False))
      # System messages also follow a result; only model output starts a turn
      if isinstance(m, (AssistantMessage, StreamEvent)) and not r['running']:
        with cond:  # A turn the session started itself (agent done, timer)
          r.update(running = True, started = time.time(), error = None)
          if sid in agents.sessions: agents.sessions[sid]['state'] = 'working'
          changed(True)
      on_message(sid, r, m)
      if isinstance(m, ResultMessage): done(sid)
  except Exception as e:
    runs.get(sid, {})['error'] = f'{type(e).__name__}: {e}' + ''.join('\n' + l for l in c.stderr)
  finally:
    if clients.get(sid) is c: clients.pop(sid, None)
    tasks.pop(sid, None)
    done(sid)


def done(sid):
  'A turn ended; the client stays connected.'
  for aid, (fut, s, _, _) in list(waits.items()):
    if s == sid and not fut.done(): loop.call_soon(fut.cancel)
  with cond:
    r = runs.get(sid)
    if r: r.update(running = False, partial = '', stopping = False)
    s = agents.sessions.get(sid)
    if s:
      s['path'] = find_transcript(sid) or s['path']
      s['state'], s['last'] = 'idle', time.time()
      s['title'] = s['title'] or agents.tail_info(s['path'])['title']
      s.update(agents.context_of(s['path']))
    changed(True)


async def turn(sid, prompt, opts):
  r = runs[sid]
  try:
    c = clients.get(sid)
    if c and c.opts.get('effort') != opts.get('effort'):
      await disconnect(sid)  # effort has no setter: a new client takes it
      c = None
    if not c: c = await connect(sid, opts)
    else:
      if opts.get('model') and opts['model'] != c.opts.get('model'): await c.set_model(opts['model'])
      if opts.get('permission_mode') != c.opts.get('permission_mode'):
        await c.set_permission_mode(opts['permission_mode'])
      c.opts.update(model = opts.get('model'), permission_mode = opts.get('permission_mode'))
    await c.query(prompt)
  except Exception as e:
    r['error'] = f'{type(e).__name__}: {e}'
    done(sid)


async def disconnect(sid):
  c, t = clients.pop(sid, None), tasks.pop(sid, None)
  if t: t.cancel()
  if c:
    try: await c.disconnect()
    except Exception: pass


def start(sid, prompt, opts):
  'Start a turn; with cond held.'
  runs[sid] = dict(running = True, started = time.time(), partial = '', asks = {}, error = None,
    stopping = False)
  mine.add(sid)
  agents.sessions[sid]['state'] = 'working'
  asyncio.run_coroutine_threadsafe(turn(sid, prompt, opts), loop)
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
    if runs.get(sid, {}).get('running'): return 409, dict(error = 'A turn is running')
    try: written = os.path.getmtime(s['path'])
    except OSError: written = 0
    if sid not in mine and not q.get('force') and time.time() - RECENT < max(s['last'], written):
      return 409, dict(warn = 'recent')
    start(sid, prompt, dict(turn_options(q, s['cwd']), resume = sid))
  return 200, dict(id = sid)


def new(q):
  cwd = os.path.realpath(os.path.expanduser(q['cwd']))
  if not os.path.isdir(cwd): return 400, dict(error = 'No such directory')
  sid = str(uuid.uuid4())
  # Claude Code names the project folder after the directory
  path = os.path.join(agents.PROJECTS, ''.join(c if c.isalnum() else '-' for c in cwd), sid + '.jsonl')
  with cond:
    s = agents.session(sid, path, time.time())
    s.update(cwd = cwd, repo = agents.repo_of(cwd), keep = True)
    start(sid, q['prompt'], dict(turn_options(q, cwd), session_id = sid))
  return 200, dict(id = sid)


def answer(q):
  from claude_agent_sdk import PermissionResultAllow, PermissionResultDeny
  fut, sid, tool, inp = waits.get(q['ask']) or (None,) * 4
  if not fut or sid != q['id']: return 404, dict(error = 'No such question')
  if q.get('deny'):
    msg = 'The user declined to answer.' if tool == 'AskUserQuestion' else 'The user denied this.'
    res = PermissionResultDeny(message = msg)
  elif tool == 'AskUserQuestion':
    notes = {k: dict(notes = v) for k, v in (q.get('notes') or {}).items() if v}
    res = PermissionResultAllow(updated_input = dict(inp, answers = q['answers'],
      **(dict(annotations = notes) if notes else {})))
  else: res = PermissionResultAllow(updated_input = inp)
  loop.call_soon_threadsafe(lambda: fut.done() or fut.set_result(res))
  return 200, {}


async def interrupt(sid):
  'Interrupt the turn; the client and its background agents stay.'
  from claude_agent_sdk import PermissionResultDeny
  c = clients.get(sid)
  if not c: return
  for fut, s, _, _ in list(waits.values()):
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
    if not s or not os.path.exists(s['path']): return 404, dict(error = 'Unknown session')
    path = os.path.realpath(s['path'])
    if not path.startswith(agents.PROJECTS + '/'): return 400, dict(error = 'Not in ~/.claude/projects')
    move(path, os.path.join(agents.ARCHIVE, os.path.relpath(path, agents.PROJECTS)))
    del agents.sessions[sid]
    runs.pop(sid, None)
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


def slash_commands(cwd):
  'Slash commands for a directory: from the CLI, which starts without a model call.'
  if cwd not in commands:
    async def fetch():
      from claude_agent_sdk import ClaudeAgentOptions, ClaudeSDKClient
      c = ClaudeSDKClient(ClaudeAgentOptions(cwd = cwd))
      try:
        await c.connect()
        return (await c.get_server_info() or {}).get('commands', [])
      finally: await c.disconnect()
    commands[cwd] = asyncio.run_coroutine_threadsafe(fetch(), loop).result(30)
  return [dict(name = c['name'], description = c.get('description', ''),
    hint = c.get('argumentHint', '')) for c in commands[cwd]]


def dirs():
  root = workspace.projects
  return sorted(os.path.join(root, d) for d in os.listdir(root)
    if not d.startswith('.') and os.path.isdir(os.path.join(root, d)))


def state_json(): return json.dumps(runs)


POST = dict(send = send, new = new, answer = answer, stop = stop, archive = archive,
  restore = restore)
