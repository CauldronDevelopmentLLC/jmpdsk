'HTTP: docs, widgets and the app; agents, hooks and SSE; remote mode.  See API.md.'
import html, http.client, http.server, json, mimetypes, os, socketserver, sys, time
from urllib.parse import parse_qs, quote, unquote, urlparse
from . import approvals, artifacts, auth, modules, workspace
from .core import bump, cond, versions

IMAGES = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
  '.gif': 'image/gif', '.webp': 'image/webp', '.svg': 'image/svg+xml'}
# Headers a proxied artifact neither gets nor sends: hop by hop, and jmpdsk's own
DROP = {'connection', 'keep-alive', 'proxy-connection', 'te', 'trailer', 'transfer-encoding',
  'upgrade', 'host', 'authorization', 'cookie'}
# POST paths that answer JSON: f(body) -> (code, body)
API = {**{'/_artifacts/' + k: f for k, f in artifacts.POST.items()},
  '/_approvals/ask': modules.ask, '/_approvals/answer': approvals.answer}


class Handler(http.server.BaseHTTPRequestHandler):
  def setup(self):
    if self.server.tls:  # here, not in accept(): a slow client holds up no other
      self.request.settimeout(10)
      self.request.do_handshake()
      self.request.settimeout(None)
    super().setup()

  def end_headers(self):
    self.send_header('Cache-Control', 'no-store')
    super().end_headers()

  def send_body(self, body, kind, code = 200):
    body = body.encode() if isinstance(body, str) else body
    self.send_response(code)
    self.send_header('Content-Type', kind)
    self.send_header('Content-Length', str(len(body)))
    self.end_headers()
    self.wfile.write(body)

  def send_json(self, body, code = 200):
    self.send_body(body if isinstance(body, str) else json.dumps(body), 'application/json', code)

  def redirect(self, url, code = 301):
    self.send_response(code)
    self.send_header('Location', url)
    self.end_headers()

  def allowed(self):
    'Signed in; scripts use the token, a browser must post from a page of this server.'
    how = auth.check(self)
    if how == 'cookie' and not auth.same_origin(self): self.send_error(403)
    else: return how

  def do_POST(self):
    if not self.allowed(): return
    if self.path.startswith('/_a/'): return self.artifact(urlparse(self.path))
    data = self.rfile.read(int(self.headers.get('Content-Length', 0)))
    f = API.get(self.path)
    if f:
      try: code, body = f(json.loads(data))
      except (ValueError, KeyError, TypeError, AttributeError): return self.send_error(400)
      return self.send_json(body, code)
    if self.path.startswith('/_remote/'):
      try:
        q = json.loads(data)
        f = modules.action('POST', self.path[9:], q)
        if not f: return self.send_error(404)
        code, body = f(q)
      except (ValueError, KeyError, TypeError, AttributeError): return self.send_error(400)
      except OSError as e: code, body = 500, dict(error = str(e))
      return self.send_json(body, code)
    try:
      f = modules.hook(self.path)
      if f: e = json.loads(data)
      elif self.path == '/_status':
        q = parse_qs(data.decode())
        name, line = q['name'][0], q.get('line', [''])[0][:300]
      else: return self.send_error(404)
      with cond:
        if f: f(e)
        else: modules.statuses[name] = (modules.statuses.get(name, []) + [[time.time(), line]])[-5:]
        bump('agents')
    except (ValueError, KeyError, AttributeError): return self.send_error(400)
    self.send_response(200)  # empty 2xx: a hook that neither blocks nor says anything
    self.send_header('Content-Length', '0')
    self.end_headers()

  def do_GET(self):
    if not auth.check(self): return
    url = urlparse(self.path)
    q = parse_qs(url.query)
    if url.path == '/_events': return self.events('agents' in url.query, 'open' in url.query)
    if url.path == '/_workspace': return self.send_json(workspace.workspace_json)
    if url.path == '/_docs': return self.send_json(workspace.docs())
    if url.path == '/_agents':
      with cond: return self.send_json(modules.agents_json())
    if url.path == '/_log':
      try: log = modules.read_log(q['path'][0], int(q.get('offset', ['-1'])[0]))
      except (KeyError, ValueError, OSError): log = None
      return self.send_json(log) if log else self.send_error(404)
    if url.path == '/_image': return self.image(q.get('path', [''])[0])
    if url.path == '/_approvals/wait':
      code, body = approvals.wait(q.get('id', [''])[0])
      return self.send_json(body, code)
    if url.path == '/_artifacts':
      with cond: return self.send_json(artifacts.listing())
    if url.path.startswith('/_remote/'):
      if not modules.remote: return self.send_error(404)
      if url.path == '/_remote/events': return self.remote_events()
      if url.path == '/_remote/dirs': return self.send_json(modules.dirs())
      q = {k: v[0] for k, v in q.items()}
      f = modules.action('GET', url.path[9:], q)
      if not f: return self.send_error(404)
      try: return self.send_json(f(q))
      except Exception as e: return self.send_json(dict(error = str(e)), 500)

    art = url.path.startswith('/_a/')
    if art:
      a, rest = artifacts.find(url.path)
      if a and a['kind'] == 'proxy': return self.proxy(a, rest, url)
      path = a and artifacts.translate(a, rest)
    else: path = workspace.translate(unquote(url.path))
    if not path: return self.send_error(404)
    app = path == workspace.APP or path.startswith(workspace.APP + '/')
    if app and not os.path.exists(workspace.APP):
      first = workspace.ws.get('docs')
      if url.path == '/' and first: return self.redirect('/' + first[0].strip('/') + '/', 302)
      return self.send_error(404)
    if os.path.isdir(path):
      if not url.path.endswith('/'): return self.redirect(url.path + '/')
      path = next((os.path.join(path, n) for n in ('index.html', 'plan.html')
        if os.path.exists(os.path.join(path, n))), path)
      if art and os.path.isdir(path): return self.listing(path)
    # History routing: an app path that is not a file gets the app
    if app and not os.path.exists(path) and '.' not in os.path.basename(url.path):
      path = os.path.join(workspace.APP, 'index.html')
    if not os.path.isfile(path): return self.send_error(404)
    with open(path, 'rb') as f: body = f.read()
    if app or not path.endswith('.html'):
      return self.send_body(body, mimetypes.guess_type(path)[0] or 'application/octet-stream')
    if 'noreload' not in url.query:
      i = body.lower().rfind(b'</body>')
      body = body[:i] + workspace.INJECT + body[i:] if i != -1 else body + workspace.INJECT
    self.send_body(body, 'text/html; charset=utf-8')

  def do_DELETE(self):
    'DELETE /_artifacts/<id>; other methods reach only proxied artifacts.'
    if not self.allowed(): return
    url = urlparse(self.path)
    if url.path.startswith('/_a/'): return self.artifact(url)
    if self.command != 'DELETE' or not url.path.startswith('/_artifacts/'): return self.send_error(404)
    code, body = artifacts.remove(unquote(url.path[12:]))
    self.send_json(body, code)
  do_PUT = do_PATCH = do_OPTIONS = do_DELETE

  def artifact(self, url):
    'A request other than GET to /_a/: only a proxied artifact takes it.'
    a, rest = artifacts.find(url.path)
    if a and a['kind'] == 'proxy': return self.proxy(a, rest, url)
    self.send_error(405 if a else 404)

  def proxy(self, a, rest, url):
    'Pass the request on to the loopback server of artifact a; stream its answer back.'
    if rest is None: return self.redirect(url.path + '/')
    n = int(self.headers.get('Content-Length', 0))
    body = self.rfile.read(n) if n else None
    hs = {k: v for k, v in self.headers.items() if k.lower() not in DROP}
    ours = f'jmpdsk-{self.server.server_address[1]}='
    cookies = [c for c in self.headers.get('Cookie', '').split('; ') if c and not c.startswith(ours)]
    if cookies: hs['Cookie'] = '; '.join(cookies)
    hs.update({'X-Forwarded-Prefix': f'/_a/{a["id"]}', 'X-Forwarded-Host': self.headers.get('Host', ''),
      'X-Forwarded-Proto': 'https' if self.server.tls else 'http'})
    conn = http.client.HTTPConnection('127.0.0.1', a['port'], timeout = 10)
    try:
      conn.request(self.command, a['path'].rstrip('/') + '/' + rest + ('?' + url.query if url.query else ''),
        body, hs)
      sock = conn.sock  # the response may take it over
      r = conn.getresponse()
      sock.settimeout(None)  # a stream (SSE) may idle
    except OSError as e:
      conn.close()
      return self.send_body(f'Nothing answers on 127.0.0.1:{a["port"]}: {e}', 'text/plain; charset=utf-8', 502)
    self.send_response(r.status, r.reason)
    for k, v in r.getheaders():
      if k.lower() not in DROP: self.send_header(k, artifacts.location(a, v) if k.lower() == 'location' else v)
    self.end_headers()
    try:
      while chunk := r.read1(65536):
        self.wfile.write(chunk)
        self.wfile.flush()
    except OSError: pass
    finally:
      r.close()
      conn.close()

  def listing(self, path):
    'A folder artifact without index.html: links to its files.'
    names = sorted(n + '/' * os.path.isdir(os.path.join(path, n)) for n in os.listdir(path) if n[0] != '.')
    links = ''.join(f'<li><a href="{quote(n)}">{html.escape(n)}</a>' for n in names)
    self.send_body(f'<!doctype html><meta charset="utf-8"><title>{html.escape(os.path.basename(path))}'
      f'</title><ul>{links}</ul>', 'text/html; charset=utf-8')

  def image(self, path):
    'An image named in a transcript: only images, only under the project or scratch dirs.'
    path = os.path.realpath(path)
    kind = IMAGES.get(os.path.splitext(path)[1].lower())
    roots = (workspace.projects + '/', '/tmp/')  # agents' screenshots land in /tmp
    if not kind or not path.startswith(roots) or not os.path.isfile(path):
      return self.send_error(404)
    with open(path, 'rb') as f: self.send_body(f.read(), kind)

  def stream(self, step):
    'SSE: write what step() returns, or a ping, until the client leaves or the token changes.'
    self.send_response(200)
    self.send_header('Content-Type', 'text/event-stream')
    self.end_headers()
    token = auth.token()  # a new one ends the stream; the client must sign in again
    try:
      while token == auth.token():
        msg, pause = step()
        self.wfile.write(msg or b': ping\n\n')
        self.wfile.flush()
        time.sleep(pause)
    except (BrokenPipeError, ConnectionResetError): pass

  def events(self, with_agents, with_open = False):
    '''Changed file URLs (unnamed), "workspace", with agents "agents" and
    "artifacts", with open an "open" per artifact to show (an app window).'''
    kinds = ('files', 'workspace') + (('agents', 'artifacts') if with_agents else ()) + \
      (('open',) if with_open else ())
    with cond: seen = {k: versions[k] for k in kinds}
    def step():
      new = lambda: [k for k in kinds if versions[k] != seen[k]]
      with cond:
        cond.wait_for(new, timeout = 15)
        msg, ks = b'', new()
        for k in ks:
          old, seen[k] = seen[k], versions[k]
          if k == 'open': msg += b''.join(b'event: open\ndata: ' + json.dumps('artifact:' + i).encode() +
            b'\n\n' for n, i in artifacts.opened if n > old)
          elif k == 'files': msg += b'data: ' + workspace.changed_urls.encode() + b'\n\n'
          elif k == 'workspace': msg += b'event: workspace\ndata: ' + workspace.workspace_json.encode() + b'\n\n'
          elif k == 'artifacts': msg += b'event: artifacts\ndata: ' + json.dumps(artifacts.listing()).encode() + b'\n\n'
          else: msg += b'event: agents\ndata: ' + modules.agents_json().encode() + b'\n\n'
      return msg, 0.3 if 'agents' in ks else 0  # coalesce bursts of hook events
    if not with_open: return self.stream(step)
    with cond: artifacts.windows[0] += 1
    try: self.stream(step)
    finally:
      with cond: artifacts.windows[0] -= 1

  def remote_events(self):
    'The remote turn state whenever it changes; the first on connect.'
    seen = [-1]
    def step():
      with cond:
        cond.wait_for(lambda: versions['remote'] != seen[0], timeout = 15)
        msg = None if versions['remote'] == seen[0] else \
          b'data: ' + modules.runs_json().encode() + b'\n\n'
        seen[0] = versions['remote']
      return msg, 0.1  # coalesce streamed text
    self.stream(step)

  def log_message(self, *args): pass


class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
  daemon_threads = True
  allow_reuse_address = True
  tls = False

  def handle_error(self, request, address):
    # Failed handshakes (untrusted cert, plain HTTP) and dropped clients: no traceback
    if not isinstance(sys.exc_info()[1], OSError): super().handle_error(request, address)
