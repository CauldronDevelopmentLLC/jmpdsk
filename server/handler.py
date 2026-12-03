'HTTP: docs, widgets and the app; agents, hooks and SSE; remote mode.  See API.md.'
import http.server, json, mimetypes, os, socketserver, sys, time
from urllib.parse import parse_qs, unquote, urlparse
from . import agents, auth, remote, usage, workspace
from .core import bump, cond, versions

IMAGES = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
  '.gif': 'image/gif', '.webp': 'image/webp', '.svg': 'image/svg+xml'}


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

  def do_POST(self):
    how = auth.check(self)
    if not how: return
    # A browser's POST must come from a page of this server; scripts use the token
    if how == 'cookie' and not auth.same_origin(self): return self.send_error(403)
    data = self.rfile.read(int(self.headers.get('Content-Length', 0)))
    if self.path.startswith('/_remote/'):
      f = remote.POST.get(self.path[9:])
      if not remote.enabled or not f: return self.send_error(404)
      try: code, body = f(json.loads(data))
      except (ValueError, KeyError, TypeError): return self.send_error(400)
      except OSError as e: code, body = 500, dict(error = str(e))
      return self.send_json(body, code)
    try:
      if self.path in ('/_hook', '/_statusline'): e = json.loads(data)
      elif self.path == '/_status':
        q = parse_qs(data.decode())
        name, line = q['name'][0], q.get('line', [''])[0][:300]
      else: return self.send_error(404)
      with cond:
        if self.path == '/_hook': agents.on_hook(e)
        elif self.path == '/_statusline': usage.on_statusline(e)
        else: agents.statuses[name] = (agents.statuses.get(name, []) + [[time.time(), line]])[-5:]
        bump('agents')
    except (ValueError, KeyError, AttributeError): return self.send_error(400)
    self.send_response(200)  # empty 2xx: a hook that neither blocks nor says anything
    self.send_header('Content-Length', '0')
    self.end_headers()

  def do_GET(self):
    if not auth.check(self): return
    url = urlparse(self.path)
    q = parse_qs(url.query)
    if url.path == '/_events': return self.events('agents' in url.query)
    if url.path == '/_workspace': return self.send_json(workspace.workspace_json)
    if url.path == '/_docs': return self.send_json(workspace.docs())
    if url.path == '/_agents':
      with cond: return self.send_json(agents.agents_json())
    if url.path == '/_log':
      try: log = agents.read_log(q['path'][0], int(q.get('offset', ['-1'])[0]))
      except (KeyError, ValueError, OSError): log = None
      return self.send_json(log) if log else self.send_error(404)
    if url.path == '/_image': return self.image(q.get('path', [''])[0])
    if url.path.startswith('/_remote/'):
      if not remote.enabled: return self.send_error(404)
      if url.path == '/_remote/events': return self.remote_events()
      if url.path == '/_remote/dirs': return self.send_json(remote.dirs())
      if url.path == '/_remote/commands':
        try: return self.send_json(remote.slash_commands(q['cwd'][0]))
        except Exception as e: return self.send_json(dict(error = str(e)), 500)
      if url.path == '/_remote/models':
        try: return self.send_json(remote.models(q.get('cwd', [workspace.projects])[0]))
        except Exception as e: return self.send_json(dict(error = str(e)), 500)
      return self.send_error(404)

    path = workspace.translate(unquote(url.path))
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

  def image(self, path):
    'An image named in a transcript: only images, only under the project or scratch dirs.'
    path = os.path.realpath(path)
    kind = IMAGES.get(os.path.splitext(path)[1].lower())
    roots = (workspace.projects + '/', f'/tmp/claude-{os.getuid()}/')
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

  def events(self, with_agents):
    'Changed file URLs (unnamed), "workspace", and with agents "agents".'
    kinds = ('files', 'workspace') + (('agents',) if with_agents else ())
    with cond: seen = {k: versions[k] for k in kinds}
    def step():
      new = lambda: [k for k in kinds if versions[k] != seen[k]]
      with cond:
        cond.wait_for(new, timeout = 15)
        msg, ks = b'', new()
        for k in ks:
          seen[k] = versions[k]
          if k == 'files': msg += b'data: ' + workspace.changed_urls.encode() + b'\n\n'
          elif k == 'workspace': msg += b'event: workspace\ndata: ' + workspace.workspace_json.encode() + b'\n\n'
          else: msg += b'event: agents\ndata: ' + agents.agents_json().encode() + b'\n\n'
      return msg, 0.3 if 'agents' in ks else 0  # coalesce bursts of hook events
    self.stream(step)

  def remote_events(self):
    'The remote turn state whenever it changes; the first on connect.'
    seen = [-1]
    def step():
      with cond:
        cond.wait_for(lambda: versions['remote'] != seen[0], timeout = 15)
        msg = None if versions['remote'] == seen[0] else \
          b'data: ' + remote.state_json().encode() + b'\n\n'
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
