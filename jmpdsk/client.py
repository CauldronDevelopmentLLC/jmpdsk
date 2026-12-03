'''Requests to the running server: jmpdsk hook, status and statusline, and
those of jmpdsk artifact.  To $JMPDSK_URL, else https://localhost:
$JMPDSK_PORT (8253), with the token; the self-signed cert.pem, if any, is
the CA.'''
import json, os, ssl, sys, urllib.request
from urllib.parse import urlencode
from . import auth


def base(): return os.environ.get('JMPDSK_URL') or f'https://localhost:{os.environ.get("JMPDSK_PORT", 8253)}'


def request(method, path, data = None, timeout = 10):
  cert = os.path.join(auth.DIR, 'cert.pem')
  ctx = ssl.create_default_context(cafile = cert if os.path.exists(cert) else None)
  req = urllib.request.Request(base() + path, data, method = method,
    headers = {'Authorization': 'Bearer ' + auth.token()})
  return urllib.request.build_opener(urllib.request.ProxyHandler({}),
    urllib.request.HTTPSHandler(context = ctx)).open(req, timeout = timeout)


def post(path, data):
  'Prints nothing and never fails: a hook must not get in the way.'
  try: request('POST', path, data, 1).close()
  except Exception: pass


def hook():
  'Claude Code command hook: posts the event on stdin; a PermissionRequest waits for the owner.'
  if os.environ.get('JMPDSK_PROBE'): return  # jmpdsk asking the CLI for its commands: no session
  data = sys.stdin.buffer.read()
  if b'"PermissionRequest"' in data and json.loads(data).get('hook_event_name') == 'PermissionRequest':
    return approval(data)
  post('/_hook', data)


def approval(data):
  '''Ask the owner in the app and print the decision.  Unreachable, not
  listed, gone or timed out: print nothing, and Claude Code asks its own way.'''
  try:
    with request('POST', '/_approvals/ask', data, 5) as r: aid = json.load(r).get('id')
    while aid:
      with request('GET', '/_approvals/wait?' + urlencode(dict(id = aid)), timeout = 60) as r:
        d = json.load(r).get('decision')
      if d: return print(json.dumps(dict(hookSpecificOutput = dict(hookEventName = 'PermissionRequest',
        decision = d))), flush = True)
  except Exception: pass


def status(name, line):
  'A status line on the agents page.'
  post('/_status', urlencode(dict(name = name, line = line)).encode())


def statusline():
  '''Claude Code statusLine command: prints a short line and posts the status
  JSON (plan usage, context window) for the agents page.'''
  data = sys.stdin.buffer.read()
  try:
    d = json.loads(data)
    c, r = d.get('context_window') or {}, d.get('rate_limits') or {}
    out = [(d.get('model') or {}).get('display_name', '')]
    if c.get('used_percentage') is not None: out.append('ctx %d%%' % c['used_percentage'])
    for k, n in ('five_hour', '5h'), ('seven_day', '7d'):
      if (r.get(k) or {}).get('used_percentage') is not None: out.append('%s %d%%' % (n, r[k]['used_percentage']))
    print(' · '.join(x for x in out if x), flush = True)
  except (ValueError, AttributeError, TypeError): pass
  post('/_statusline', data)
