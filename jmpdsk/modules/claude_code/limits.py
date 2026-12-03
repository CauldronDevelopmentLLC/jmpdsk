'Plan limits from Anthropic, token totals from transcripts, context windows.'
from datetime import datetime
import glob, json, os, time, urllib.request
from . import login
from ...core import DAY, bump, cond, read_json

PROJECTS = os.path.realpath(os.path.expanduser('~/.claude/projects'))
CREDENTIALS = os.path.expanduser('~/.claude/.credentials.json')
CACHE = os.path.expanduser('~/.cache/jmpdsk-usage.json')  # survives restarts
usage, windows, tokens = {}, {}, {}  # plan limits; context window by model; token totals


def state():
  'Plan limits only with a subscription login.'
  return dict(usage = usage if login.subscribed() else {}, windows = windows, tokens = tokens)


def load_cache():
  c = read_json(CACHE)
  usage.update(c.get('usage', {})); windows.update(c.get('windows', {}))


def save_cache():
  try:
    os.makedirs(os.path.dirname(CACHE), exist_ok = True)
    with open(CACHE, 'w') as f: json.dump(dict(usage = usage, windows = windows), f)
  except OSError: pass


def on_statusline(d):
  learn((d.get('model') or {}).get('id'), (d.get('context_window') or {}).get('context_window_size'))


def learn(model, size):
  'A model\'s context window size, from the statusline or an SDK result.'
  if model and size and windows.get(model) != size:
    windows[model] = size
    save_cache()


# Token totals from all transcripts, read incrementally: path -> [offset, events]
scanned, seen_ids = {}, set()

def scan_tokens():
  'Sum tokens of every model call in the last 5 hours and 7 days.'
  now = time.time()
  for path in glob.glob(PROJECTS + '/**/*.jsonl', recursive = True):
    try:
      if os.path.getmtime(path) < now - 7 * DAY: continue
      off, events = scanned.setdefault(path, [0, []])
      with open(path, 'rb') as f:
        f.seek(off)
        data = f.read()
    except OSError: continue
    end = data.rfind(b'\n') + 1  # whole lines only
    scanned[path][0] = off + end
    for line in data[:end].split(b'\n'):
      if b'"usage"' not in line: continue
      try:
        r = json.loads(line)
        m = r['message']; u = m['usage']
        t = datetime.fromisoformat(r['timestamp'].replace('Z', '+00:00')).timestamp()
      except (ValueError, KeyError, TypeError): continue
      if m.get('id') in seen_ids: continue  # one call is logged once per content block
      seen_ids.add(m.get('id'))
      events.append((t, (u.get('input_tokens') or 0) + (u.get('cache_creation_input_tokens') or 0),
        u.get('cache_read_input_tokens') or 0, u.get('output_tokens') or 0))
  out = {}
  for name, span in (('five_hour', 5 * 3600), ('seven_day', 7 * DAY)):
    tot = [0, 0, 0, 0]
    for _, events in scanned.values():
      for e in events:
        if now - span < e[0]:
          tot[0] += 1; tot[1] += e[1]; tot[2] += e[2]; tot[3] += e[3]
    out[name] = dict(calls = tot[0], input = tot[1], cached = tot[2], output = tot[3])
  for v in scanned.values(): v[1] = [e for e in v[1] if now - 7 * DAY < e[0]]
  return out


def fetch_limits():
  'Plan limits as the Claude Code extension shows them (undocumented endpoint).'
  # The login token is read fresh each time (Claude Code refreshes it), sent
  # only to Anthropic, and never logged or stored.
  token = read_json(CREDENTIALS).get('claudeAiOauth', {}).get('accessToken')
  if not token: return
  req = urllib.request.Request('https://api.anthropic.com/api/oauth/usage', headers = {
    'Authorization': 'Bearer ' + token, 'anthropic-beta': 'oauth-2025-04-20'})
  try:
    with urllib.request.urlopen(req, timeout = 10) as r: d = json.load(r)
  except (OSError, ValueError): return
  return [dict(kind = l.get('kind'), group = l.get('group'), percent = l.get('percent_precise',
    l.get('percent')), severity = l.get('severity'), resets_at = l.get('resets_at'),
    model = ((l.get('scope') or {}).get('model') or {}).get('display_name'))
    for l in d.get('limits') or []]


def limits_loop():
  'The login state and plan limits, every 150 s and at once after a login or logout.'
  while True:
    login.changed.clear()
    login.refresh()
    limits = fetch_limits() if login.subscribed() else None
    if limits is not None:
      with cond:
        usage.clear(); usage.update(limits = limits, updated = time.time())
        bump('agents')
      save_cache()
    login.changed.wait(150)


def tokens_loop():
  while True:
    t = scan_tokens()
    with cond:
      tokens.clear(); tokens.update(t)
      bump('agents')
    time.sleep(60)
