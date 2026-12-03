'''Claude Code timers (CronCreate jobs) per session, with next fire times.

A timer is {id, cron, prompt, recurring, durable, created}.  It leaves on
CronDelete, when a one-shot has fired, on SessionEnd and after EXPIRE.  A
non-durable timer also dies with its process: a new process (SessionStart
other than compact), or a "cost-state" record, which the CLI writes when a
process ends.'''
from datetime import datetime, timedelta
import json, os, re, time
from ...core import DAY, read_json

EXPIRE = 7 * DAY  # Claude Code's "Auto-expires after 7 days"


def field(s, lo, hi):
  out = set()
  for part in s.split(','):
    r, _, step = part.partition('/')
    if r == '*': a, b = lo, hi
    else:
      a, _, b = r.partition('-')
      a = int(a); b = int(b) if b else hi if step else a
    out.update(range(a, b + 1, int(step or 1)))
  return out


def next_fire(cron, t):
  'Next time after t that a 5-field cron matches, in local time; None if never.'
  try:
    f = cron.split()
    m, h, dom, mon, dow = (field(s, lo, hi) for s, (lo, hi) in
      zip(f, ((0, 59), (0, 23), (1, 31), (1, 12), (0, 7))))
  except ValueError: return
  if len(f) != 5: return
  if 7 in dow: dow.add(0)
  either = f[2][0] != '*' and f[4][0] != '*'  # both restricted: either one matches
  d = datetime.fromtimestamp(t).replace(second = 0, microsecond = 0) + timedelta(minutes = 1)
  end = d + timedelta(days = 4 * 366)
  while d < end:
    a, b = d.day in dom, (d.weekday() + 1) % 7 in dow
    if d.month not in mon or not (a or b if either else a and b):
      d = (d + timedelta(days = 1)).replace(hour = 0, minute = 0)
    elif d.hour not in h: d = (d + timedelta(hours = 1)).replace(minute = 0)
    elif d.minute not in m: d += timedelta(minutes = 1)
    else: return d.timestamp()


def job_id(resp):
  'The job id from a CronCreate result: a dict with id, or its text.'
  if isinstance(resp, dict) and resp.get('id'): return resp['id']
  m = re.search(r'\bjob (\w+)', json.dumps(resp))
  return m[1] if m else None


def on_tool(timers, name, inp, resp, t):
  'Apply a CronCreate or CronDelete call to a session timers dict.'
  inp = inp if isinstance(inp, dict) else {}
  if name == 'CronDelete': timers.pop(inp.get('id'), None)
  elif name == 'CronCreate' and inp.get('cron'):
    jid = job_id(resp)
    if jid: timers[jid] = dict(id = jid, cron = inp['cron'], prompt = inp.get('prompt', ''),
      recurring = inp.get('recurring', True) is not False, durable = bool(inp.get('durable')),
      created = t)


def process_ended(timers):
  for jid in [k for k, j in timers.items() if not j['durable']]: del timers[jid]


def stamp(r):
  try: return datetime.fromisoformat(r['timestamp'].replace('Z', '+00:00')).timestamp()
  except (KeyError, AttributeError, ValueError): return time.time()


def rebuild(path):
  'Timers from the CronCreate and CronDelete calls in a transcript.'
  timers, calls = {}, {}
  try:
    with open(path, 'rb') as f:
      for line in f:
        if b'"Cron' not in line and b'humanSchedule' not in line and \
          b'"cost-state"' not in line: continue
        try: r = json.loads(line)
        except ValueError: continue
        if r.get('type') == 'cost-state': process_ended(timers)
        content = (r.get('message') or {}).get('content')
        for c in content if isinstance(content, list) else []:
          if c.get('type') == 'tool_use' and c.get('name') in ('CronCreate', 'CronDelete'):
            calls[c.get('id')] = c['name'], c.get('input'), stamp(r)
          elif c.get('type') == 'tool_result' and c.get('tool_use_id') in calls:
            name, inp, t = calls.pop(c['tool_use_id'])
            on_tool(timers, name, inp, r.get('toolUseResult') or c.get('content'), t)
  except OSError: pass
  return timers


durable_cache = {}  # file -> (mtime, timers)

def durable(cwd):
  'Durable jobs in <cwd>/.claude/scheduled_tasks.json: a list, or {"tasks": [...]}.'
  if not cwd: return {}
  p = os.path.join(cwd, '.claude/scheduled_tasks.json')
  try: t = os.path.getmtime(p)
  except OSError: return {}
  if durable_cache.get(p, (None,))[0] != t:
    d = read_json(p)
    out = {}
    for j in d.get('tasks', []) if isinstance(d, dict) else d if isinstance(d, list) else []:
      if not isinstance(j, dict) or not j.get('id') or not j.get('cron'): continue
      c = j.get('createdAt') or j.get('created') or t
      out[j['id']] = dict(id = j['id'], cron = j['cron'], prompt = j.get('prompt', ''),
        recurring = j.get('recurring', True) is not False, durable = True,
        created = c / 1000 if 1e11 < c else c)
    durable_cache[p] = t, out
  return durable_cache[p][1]


def listing(now, *groups):
  'Live timers of the timer dicts with their next fire time, soonest first.  Drops dead ones.'
  out = []
  for timers in groups:
    for jid, j in list(timers.items()):
      first = next_fire(j['cron'], j['created'])
      if now - EXPIRE > j['created'] or not j['recurring'] and (first or 0) < now:
        del timers[jid]
        continue
      out.append(dict(j, next = next_fire(j['cron'], now) if j['recurring'] else first))
  return sorted(out, key = lambda j: j['next'] or float('inf'))
