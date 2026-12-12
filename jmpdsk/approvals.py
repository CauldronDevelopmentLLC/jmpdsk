'''What waits on the owner: tool approvals and questions of every session and
agent, from two sources.  A module's own asks (the Agent SDK's can_use_tool
in sessions it drives) are answered through a callback.  Hook asks (jmpdsk hook on
PermissionRequest) long-poll /_approvals/wait for the decision; one no longer
polled is dropped.  A prompt a module only hears of (a notification) is
listed without a tool: only its terminal can answer it.  See API.md,
"Approvals".'''
import sys, threading, time, uuid
from .core import bump, cond, trim

pending = {}  # id -> what the page sees: id, session, agent, tool, input, title, time
private = {}  # id -> input (whole), resolve (f(allow, x)) or polled and decision
STALE = 60  # a hook ask unpolled this long: its hook is gone
POLL = 25


def add(session, agent, tool, inp, title = '', aid = None, resolve = None):
  'A new ask; its id.  resolve(allow, x) gets the answer, else a hook polls for it.  Hold cond.'
  aid = aid or str(uuid.uuid4())
  pending[aid] = dict(id = aid, session = session, agent = agent or None, tool = tool,
    input = trim(inp or {}, 20000), title = title, time = time.time())
  if tool: private[aid] = dict(input = inp or {}, resolve = resolve, polled = time.time())
  bump('agents', 'remote')
  return aid


def of(session, agent = None):
  'The asks of a session (agent None) or of one of its agents.  Hold cond.'
  return [a for a in pending.values() if a['session'] == session and a['agent'] == agent]


def cancel(gone, why):
  '''Drop the asks gone(ask, whole input) picks: settled elsewhere, or their
  session or agent ended.  A hook then answers nothing, a callback None and
  why.  Hold cond.'''
  out = [a for a in pending.values() if gone(a, private.get(a['id'], {}).get('input', {}))]
  for a in out:
    print(f'jmpdsk: dropped {a["tool"] or "prompt"} of {a["session"]}/{a["agent"]}: {why}', file = sys.stderr)
    del pending[a['id']]
    p = private.pop(a['id'], None)
    if p and p['resolve']: p['resolve'](None, why)
  if out: bump('agents', 'remote')


def outcome(a, inp, q):
  '''An answer as (True, input to use or None) or (False, message).  A
  question's answers go into its input.'''
  ask = a['tool'] == 'AskUserQuestion'
  if q.get('deny'):
    return False, q.get('message') or ('The user declined to answer.' if ask else 'The user denied this.')
  if not ask: return True, None
  if not q.get('answers'): raise ValueError('No answers')
  notes = {k: dict(notes = v) for k, v in (q.get('notes') or {}).items() if v}
  return True, dict(inp, answers = q['answers'], **(dict(annotations = notes) if notes else {}))


def answer(q):
  'POST /_approvals/answer'
  with cond:
    a = pending.get(q['id'])
    if not a: return 404, dict(error = 'No such request')
    if not a['tool']: return 409, dict(error = 'Only its terminal can answer this')
    p = private[a['id']]
    allow, x = outcome(a, p['input'], q)
    del pending[a['id']], private[a['id']]
    if p['resolve']: p['resolve'](allow, x)
    else:  # the hook's waiting poll takes it
      private[a['id']] = dict(p, decision = dict(behavior = 'allow', **(dict(updatedInput = x) if x else {}))
        if allow else dict(behavior = 'deny', message = x))
    bump('agents', 'remote')
  return 200, {}


def wait(aid):
  'GET /_approvals/wait: the decision once answered, else {} after POLL s; 404 when gone.'
  with cond:
    if aid in private: private[aid]['polled'] = time.time()
    cond.wait_for(lambda: aid not in private or 'decision' in private[aid], POLL)
    p = private.get(aid)
    if not p or p['resolve']: return 404, dict(error = 'No such request')
    if 'decision' not in p: return 200, {}
    del private[aid]
    return 200, dict(decision = p['decision'])


def expire():
  'Drop hook asks whose hook stopped polling: it timed out, or Claude Code settled it.'
  while True:
    time.sleep(STALE / 2)
    with cond:
      gone = {k for k, p in private.items() if not p['resolve'] and p['polled'] < time.time() - STALE}
      for k in gone: private.pop(k)
      cancel(lambda a, _: a['id'] in gone, 'its hook stopped polling')


def setup(): threading.Thread(target = expire, daemon = True).start()
