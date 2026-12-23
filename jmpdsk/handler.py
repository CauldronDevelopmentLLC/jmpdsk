'HTTP: repo files, widgets and the app; agents, hooks and SSE; remote actions.  See API.md.'
import html, http.client, http.server, json, mimetypes, os, socketserver, sys, threading, time
from urllib.parse import parse_qs, quote, unquote, urlparse
from . import agents, approvals, artifacts, auth, files, issues, map, pages, settings, terminals, workspace
from .core import bump, cond, restart, versions

IMAGES = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
  '.gif': 'image/gif', '.webp': 'image/webp', '.svg': 'image/svg+xml'}
# Headers a proxied artifact neither gets nor sends: hop by hop, and jmpdsk's own
DROP = {'connection', 'keep-alive', 'proxy-connection', 'te', 'trailer', 'transfer-encoding',
  'upgrade', 'host', 'authorization', 'cookie'}
HOLD = dict(agents = .3, remote = .1)  # /_events: coalesce bursts of hook events, streamed text


def restart_server(_):
  'POST /_restart: main() stops the server and exits with RESTART, after this answer.'
  threading.Timer(.5, restart.set).start()
  return 200, {}


# POST paths that answer JSON: f(body) -> (code, body)
API = {'/_restart': restart_server, **{'/_artifacts/' + k: f for k, f in artifacts.POST.items()},
  '/_approvals/ask': agents.ask, '/_approvals/answer': approvals.answer, '/_map/groups': map.save,
  '/_workspace/repos/add': workspace.add_repo, '/_workspace/repos/remove': workspace.remove_repo,
  '/_workspace/repos/edit': workspace.edit_repo, '/_settings': settings.save}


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

  def send_body(self, body, kind, code = 200, headers = {}):
    body = body.encode() if isinstance(body, str) else body
    self.send_response(code)
    self.send_header('Content-Type', kind)
    if kind.startswith('image/svg'): self.send_header('Content-Security-Policy', pages.SANDBOX)  # it can run scripts
    for k, v in headers.items(): self.send_header(k, v)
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
    if self.path.startswith('/_issues'): return self.issue(urlparse(self.path), data)
    f = API.get(self.path)
    if f:
      try: code, body = f(json.loads(data))
      except (ValueError, KeyError, TypeError, AttributeError): return self.send_error(400)
      return self.send_json(body, code)
    if self.path.startswith('/_remote/'):
      try:
        name, _, query = self.path[9:].partition('?')
        # import: an upload, the arguments in the query
        q = dict({k: v[0] for k, v in parse_qs(query).items()}, data = data) if name == 'import' else json.loads(data)
        f = terminals.POST.get(name) or agents.action('POST', name, q)
        if not f: return self.send_error(404)
        code, body = f(q)
      except (ValueError, KeyError, TypeError, AttributeError): return self.send_error(400)
      except OSError as e: code, body = 500, dict(error = str(e))
      return self.send_json(body, code)
    try:
      f = agents.hook(self.path)
      if f: e = json.loads(data)
      elif self.path == '/_status':
        q = parse_qs(data.decode())
        name, line = q['name'][0], q.get('line', [''])[0][:300]
      else: return self.send_error(404)
      with cond:
        if f: f(e)
        else: agents.statuses[name] = (agents.statuses.get(name, []) + [[time.time(), line]])[-5:]
        bump('agents')
    except (ValueError, KeyError, AttributeError): return self.send_error(400)
    self.send_response(200)  # empty 2xx: a hook that neither blocks nor says anything
    self.send_header('Content-Length', '0')
    self.end_headers()

  def do_GET(self):
    url = urlparse(self.path)
    if url.path == '/_cert': return self.cert()  # public: a browser trusts it before signing in
    q = parse_qs(url.query, keep_blank_values = True)
    if url.path.startswith('/_p/'): return self.sandboxed(url, q)  # its key signs it in
    if url.path.startswith('/_/') and url.path != '/_/progress.json': return self.static(url)  # public: pages load them
    if not auth.check(self): return
    if url.path == '/_events': return self.events(q)
    if url.path == '/_workspace': return self.send_json(workspace.workspace_json)
    if url.path == '/_settings': return self.send_json(settings.load())
    if url.path == '/_workspace/folders':
      return self.send_json(dict(folders = [f for f in workspace.folders() if f not in workspace.repos]))
    if url.path == '/_agents':
      with cond: return self.send_json(agents.agents_json())
    if url.path == '/_log':
      try: log = agents.read_log(q['path'][0], int(q.get('first', ['-1'])[0]), min(1000, int(q.get('n', ['200'])[0])))
      except (KeyError, ValueError, OSError): log = None
      return self.send_json(log) if log else self.send_error(404)
    if url.path == '/_image': return self.image(q.get('path', [''])[0])
    if url.path == '/_approvals/wait':
      code, body = approvals.wait(q.get('id', [''])[0])
      return self.send_json(body, code)
    if url.path == '/_artifacts':
      with cond: return self.send_json(artifacts.listing())
    if url.path.startswith('/_issues'): return self.issue(url)
    if url.path == '/_files/complete':
      return self.send_json(files.complete(q.get('path', [''])[0], workspace.folder, workspace.roots))
    if url.path == '/_files':
      r = q.get('repo', [''])[0]
      if r not in workspace.roots: return self.send_error(404)
      if 'dir' in q:  # a folder's files: lines and mtime
        st = files.stats(workspace.roots[r], q['dir'][0])
        return self.send_json(dict(repo = r, dir = q['dir'][0], stats = st)) if st is not None else self.send_error(404)
      return self.send_json(dict(repo = r, **files.listing(workspace.roots[r], q.get('all', ['0'])[0] != '0')))
    if url.path == '/_/progress.json': return self.send_json(issues.progress())
    if url.path == '/_map': return self.send_json(map.build(q))
    if url.path.startswith('/_remote/'):
      if url.path == '/_remote/dirs': return self.send_json(agents.dirs())
      if url.path == '/_remote/runs':
        with cond: return self.send_json(agents.runs_json())
      if url.path == '/_remote/terminal/list': return self.send_json(terminals.listing())
      q = {k: v[0] for k, v in q.items()}
      f = agents.action('GET', url.path[9:], q)
      if not f: return self.send_error(404)
      try: r = f(q)
      except Exception as e: return self.send_json(dict(error = str(e)), 500)
      return self.send_body(r, 'application/gzip') if isinstance(r, bytes) else self.send_json(r)  # export: bytes

    if url.path.startswith('/_a/'):
      a, rest = artifacts.find(url.path)
      if a and a['kind'] == 'proxy': return self.proxy(a, rest, url)
      if a and rest is None: return self.redirect(url.path + '/')
    if at := pages.place(unquote(url.path)): return self.file(at, url, q)
    self.static(url)

  def static(self, url):
    'A file of the widgets (/_/), which hold no secrets, or of the app.'
    path = workspace.translate(unquote(url.path))
    if not path: return self.send_error(404)
    app = path == workspace.APP or path.startswith(workspace.APP + '/')
    if os.path.isdir(path): path = os.path.join(path, 'index.html')
    # History routing: an app path that is not a file gets the app
    if app and not os.path.exists(path) and '.' not in os.path.basename(url.path):
      path = os.path.join(workspace.APP, 'index.html')
    if not os.path.isfile(path): return self.send_error(404)
    with open(path, 'rb') as f: body = f.read()
    self.send_body(body, mimetypes.guess_type(path)[0] or 'application/octet-stream',
      headers = {} if app else {'Access-Control-Allow-Origin': '*'})

  def do_DELETE(self):
    '''DELETE /_artifacts/<id>, PUT and PATCH /_issues/..., PUT /<repo>/<path>;
    other methods reach only proxied artifacts.'''
    if not self.allowed(): return
    url = urlparse(self.path)
    if url.path.startswith('/_a/'): return self.artifact(url)
    if url.path.startswith('/_issues'):
      return self.issue(url, self.rfile.read(int(self.headers.get('Content-Length', 0))))
    repo, _, rel = unquote(url.path)[1:].partition('/')
    if self.command == 'PUT' and (root := '/' if repo == files.OUTSIDE else workspace.roots.get(repo)): return self.save(root, rel)
    if self.command != 'DELETE' or not url.path.startswith('/_artifacts/'): return self.send_error(404)
    code, body = artifacts.remove(unquote(url.path[12:]))
    self.send_json(body, code)
  do_PUT = do_PATCH = do_OPTIONS = do_DELETE

  def cert(self):
    'GET /_cert: the certificate, to download and trust.'
    if not self.server.cert: return self.send_error(404)
    with open(self.server.cert, 'rb') as f: body = f.read()
    self.send_response(200)
    self.send_header('Content-Type', 'application/x-x509-ca-cert')
    self.send_header('Content-Disposition', f'attachment; filename="jmpdsk-{self.server.server_address[1]}.crt"')
    self.send_header('Content-Length', str(len(body)))
    self.end_headers()
    self.wfile.write(body)

  def artifact(self, url):
    'A request other than GET to /_a/: only a proxied artifact takes it.'
    a, rest = artifacts.find(url.path)
    if a and a['kind'] == 'proxy': return self.proxy(a, rest, url)
    self.send_error(405 if a else 404)

  def issue(self, url, data = None):
    'An /_issues request: issues.request answers.'
    code, body = issues.request(self.command, unquote(url.path), parse_qs(url.query), data,
      self.headers.get('X-Jmpdsk-Session'))
    if isinstance(body, bytes): return self.send_body(body, IMAGES[os.path.splitext(url.path)[1].lower()])
    self.send_json(body, code)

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

  def find(self, root, rel, url):
    "The file rel under root, a folder's index.html or plan.html, or an artifact's folder; None once answered."
    p = files.resolve(root, rel)
    if p: return p
    p = next(filter(None, (files.resolve(root, os.path.join(rel, n)) for n in ('index.html', 'plan.html'))), None)
    d = os.path.join(root, rel)
    if not p and '/_a/' in url.path and os.path.isdir(d) and '..' not in rel.split('/'): p = d
    if not p: return self.send_error(404)
    if url.path.endswith('/'): return p
    self.redirect(url.path + '/' + ('?' + url.query if url.query else ''))

  def to_app(self, path):
    'A page opened by itself: the app shows it, sandboxed.'
    self.redirect('/#view=' + quote(pages.item(path), safe = ''), 302)

  def file(self, at, url, q):
    '''GET /<repo>/<path>, /_f/<path>, /_a/<id>/<path>: the file at (pages.place),
    or its first ?head=N bytes.  With ?page one that can run scripts moves to
    its sandboxed URL; opened in a browser tab, to the app.  Here its scripts
    never run (PDFs aside: browsers don't show them sandboxed).'''
    root, rel, n = at
    p, path = self.find(root, rel, url), unquote(url.path)
    if not p: return
    if os.path.isdir(p) or pages.active(p):
      if 'page' in q: return self.redirect(pages.url(path, n) + '?page', 302)
      if self.headers.get('Sec-Fetch-Dest') == 'document': return self.to_app(path)
      if os.path.isdir(p): return self.listing(p)
    if not path.startswith('/_a/'): files.see(p, path)  # artifacts are watched already
    self.send_file(p, q, {} if files.kind(p) == 'application/pdf' else {'Content-Security-Policy': pages.SANDBOX})

  def sandboxed(self, url, q):
    'GET /_p/<key>/<path>: a page, or an asset in its scope.  See pages.py.'
    path, n = pages.opened(unquote(url.path)) or (None, 0)
    at = path and pages.place(path, n)
    if not at or not pages.readable(path, n): return self.send_error(404)
    hs = {'Access-Control-Allow-Origin': '*', 'Referrer-Policy': 'no-referrer'}
    if 'progress' in q: return self.send_body(json.dumps(pages.progress(at[0])), 'application/json', headers = hs)
    p = self.find(*at[:2], url)
    if not p: return
    if os.path.isdir(p) or pages.active(p):
      if self.headers.get('Sec-Fetch-Dest') == 'document' and 'page' not in q: return self.to_app(path)
      hs['Content-Security-Policy'] = pages.policy(path, n,
        ('https://' if self.server.tls else 'http://') + self.headers.get('Host', ''))
      if os.path.isdir(p): return self.listing(p, hs)
    else: hs['Content-Security-Policy'] = pages.SANDBOX
    if not path.startswith('/_a/'): files.see(p, path)
    if not files.kind(p).startswith('text/html'): return self.send_file(p, q, hs)
    with open(p, 'rb') as f: self.send_body(pages.body(f.read()), 'text/html; charset=utf-8', headers = hs)

  def listing(self, path, headers = {}):
    'A folder artifact without index.html: links to its files.'
    names = sorted(n + '/' * os.path.isdir(os.path.join(path, n)) for n in os.listdir(path) if n[0] != '.')
    links = ''.join(f'<li><a href="{quote(n)}">{html.escape(n)}</a>' for n in names)
    self.send_body(pages.body(f'<!doctype html><title>{html.escape(os.path.basename(path))}</title><ul>{links}</ul>'
      .encode()), 'text/html; charset=utf-8', headers = headers)

  def send_file(self, p, q, headers):
    'File p, or its first ?head=N bytes, with its size and version.'
    v = files.stamp(p)  # before the read: a stale one fails a save, safely
    size = os.path.getsize(p)
    try: n = max(0, min(size, int(q.get('head', [size])[0])))
    except ValueError: return self.send_error(400)
    self.send_response(200)
    for k, x in {'Content-Type': files.kind(p), 'X-Content-Type-Options': 'nosniff', 'Content-Length': str(n),
        'X-File-Size': str(size), 'X-File-Version': v, **headers}.items(): self.send_header(k, x)
    self.end_headers()
    with open(p, 'rb') as f:
      while n > 0 and (b := f.read(min(n, 65536))):
        self.wfile.write(b)
        n -= len(b)

  def save(self, root, rel):
    '''PUT /<repo>/<path>: replace the existing file rel under repo folder
    root, unless If-Match is given and not its version.'''
    data = self.rfile.read(int(self.headers.get('Content-Length', 0)))
    p = files.resolve(root, rel)
    if not p: return self.send_error(404)
    code, body = files.write(p, data, self.headers.get('If-Match'))
    self.send_json(body, code)

  def image(self, path):
    'An image named in a transcript: only images, only under the workspace folder, a repo or /tmp.'
    path = os.path.realpath(path)
    kind = IMAGES.get(os.path.splitext(path)[1].lower())
    roots = tuple(r + '/' for r in [workspace.folder, *workspace.roots.values()]) + ('/tmp/',)  # agents' screenshots land in /tmp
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

  def events(self, q):
    '''Changed file URLs (unnamed), "workspace", "issues"; with agents also
    "agents", "artifacts", "terminals", "remote" (the turn state), "map" and
    "settings"; with open an "open" per artifact to show (an app window); with stream=<id> a
    "terminal" per watched terminal's state and output (POST
    /_remote/terminal/watch).  One stream per window: the browser's few
    connections per host are left for requests.'''
    kinds = ('files', 'workspace', 'issues') + \
      (('agents', 'artifacts', 'terminals', 'remote', 'map', 'settings') if 'agents' in q else ()) + \
      (('open',) if 'open' in q else ())
    sid, w, hold = q.get('stream', [None])[0], None, {}  # hold: kind -> not sent again before
    with cond:
      seen = {k: versions[k] for k in kinds}
      if sid: w = terminals.watches[sid] = {}
      artifacts.windows[0] += 'open' in q
      map.streams += 'map' in kinds
      told = dict(map.counts)  # map parts' changes told on the stream
    ready = lambda: [k for k in kinds if versions[k] != seen[k] and hold.get(k, 0) <= time.time()]
    def step():
      with cond:
        end = time.time() + 15
        while not ready() and not (w and terminals.news(w)) and time.time() < end:
          cond.wait(max(0, min([end] + [hold[k] for k in hold if versions[k] != seen[k]]) - time.time()))
        msg, ks = b'', ready()
        for k in ks:
          old, seen[k] = seen[k], versions[k]
          if k in HOLD: hold[k] = time.time() + HOLD[k]
          if k == 'open': msg += b''.join(b'event: open\ndata: ' + json.dumps('artifact:' + i).encode() +
            b'\n\n' for n, i in artifacts.opened if n > old)
          elif k == 'issues': msg += b''.join(b'event: issues\ndata: ' + d.encode() + b'\n\n'
            for n, d in issues.changes if n > old)
          elif k == 'files': msg += b'data: ' + workspace.changed_urls.encode() + b'\n\n'
          elif k == 'workspace': msg += b'event: workspace\ndata: ' + workspace.workspace_json.encode() + b'\n\n'
          elif k == 'artifacts': msg += b'event: artifacts\ndata: ' + json.dumps(artifacts.listing()).encode() + b'\n\n'
          elif k == 'terminals': msg += b'event: terminals\ndata: ' + json.dumps(terminals.listing()).encode() + b'\n\n'
          elif k == 'settings': msg += b'event: settings\ndata: ' + json.dumps(settings.load()).encode() + b'\n\n'
          elif k == 'remote': msg += b'event: remote\ndata: ' + agents.runs_json().encode() + b'\n\n'
          elif k == 'map':
            msg += b'event: map\ndata: ' + json.dumps([p for p in told if told[p] != map.counts[p]]).encode() + b'\n\n'
            told.update(map.counts)
          else: msg += b'event: agents\ndata: ' + agents.agents_json().encode() + b'\n\n'
        out = terminals.output(w) if w else b''
      return msg + out or None, .02 if out else 0  # coalesce fast output
    try: self.stream(step)
    finally:
      with cond:
        artifacts.windows[0] -= 'open' in q
        map.streams -= 'map' in kinds
        if sid and terminals.watches.get(sid) is w: del terminals.watches[sid]  # not a reconnect's

  def log_message(self, *args): pass


class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
  daemon_threads = True
  allow_reuse_address = True
  tls = False
  cert = None  # its certificate file, with tls

  def handle_error(self, request, address):
    # Failed handshakes (untrusted cert, plain HTTP) and dropped clients: no traceback
    if not isinstance(sys.exc_info()[1], OSError): super().handle_error(request, address)
