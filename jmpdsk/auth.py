'''Access: one token, session cookies signed by a secret, and TLS.

Files in DIR ($JMPDSK_CONFIG, else ~/.config/jmpdsk), readable by the
owner only: token, secret, url (the last server started's) and the
self-signed cert.pem and key.pem.  The token and secret are read on every
request, so a new token signs everyone out at once.'''
import hashlib, hmac, html, ipaddress, os, re, secrets, socket, ssl, subprocess, sys
from urllib.parse import parse_qsl, urlencode, urlparse

DIR = os.path.expanduser(os.environ.get('JMPDSK_CONFIG') or '~/.config/jmpdsk')
MAX_AGE = 400 * 86400  # the longest browsers keep a cookie
PAGE = b'''<!doctype html><title>jmpdsk: not signed in</title>
<p>Not signed in. Open the URL <code>jmpdsk serve</code> printed, or run
<code>jmpdsk url</code> to see it.</p>'''


def write(name, value):
  os.makedirs(DIR, 0o700, exist_ok = True)
  p = os.path.join(DIR, name)
  with os.fdopen(os.open(p + '.tmp', os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'w') as f:
    f.write(value + '\n')
  os.replace(p + '.tmp', p)
  return value


def read(name, make):
  try:
    with open(os.path.join(DIR, name)) as f: return f.read().strip()
  except FileNotFoundError: return write(name, make())


def token(): return read('token', lambda: secrets.token_urlsafe(32))
def new_token(): return write('token', secrets.token_urlsafe(32))


def session():
  'The session cookie value, an HMAC of the token: a new token ends every session.'
  key = read('secret', lambda: secrets.token_hex(32))
  return hmac.new(key.encode(), token().encode(), hashlib.sha256).hexdigest()


def valid(given, want): return bool(given and want) and hmac.compare_digest(given.encode(), want.encode())


def is_ip(host):
  try: return ipaddress.ip_address(host)
  except ValueError: return None


def loopback(host):
  ip = is_ip(host)
  return ip.is_loopback if ip else host == 'localhost'


def public_name(host, name):
  'A name clients reach the server at.'
  if name: return name
  if loopback(host): return 'localhost'
  return socket.gethostname() if host == '0.0.0.0' else host


def self_signed(names):
  'cert.pem and key.pem in DIR, made once with openssl for names (the first is the CN).'
  cert, key = os.path.join(DIR, 'cert.pem'), os.path.join(DIR, 'key.pem')
  if not os.path.exists(cert):
    os.makedirs(DIR, 0o700, exist_ok = True)
    san = ','.join(('IP:' if is_ip(n) else 'DNS:') + n for n in dict.fromkeys(names) if n != '0.0.0.0')
    r = subprocess.run(['openssl', 'req', '-x509', '-newkey', 'ec', '-pkeyopt',
      'ec_paramgen_curve:P-256', '-nodes', '-days', '3650', '-subj', '/CN=' + names[0],
      '-addext', 'subjectAltName=' + san, '-keyout', key, '-out', cert],
      capture_output = True, text = True)
    if r.returncode: sys.exit('openssl: ' + r.stderr)
    os.chmod(key, 0o600)
  return cert, key


def fingerprint(cert):
  'SHA-256 of the (first) certificate, as browsers show it.'
  with open(cert) as f:
    pem = re.search(r'-----BEGIN CERTIFICATE-----.+?-----END CERTIFICATE-----', f.read(), re.S)[0]
  return ':'.join('%02X' % b for b in hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).digest())


def context(cert, key):
  ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
  ctx.minimum_version = ssl.TLSVersion.TLSv1_2
  ctx.load_cert_chain(cert, key)
  return ctx


def check(h):
  '''How request h is signed in: "bearer" (scripts, hooks) or "cookie" (a
  browser).  Else None, after answering it: a GET with a valid ?token= gets
  the cookie and a page that moves to its URL without the token, others a 401.'''
  url, name = urlparse(h.path), f'jmpdsk-{h.server.server_address[1]}'
  q = parse_qsl(url.query, keep_blank_values = True)
  given = dict(q).get('token')
  if given is not None and h.command == 'GET' and valid(given, token()):
    rest = urlencode([(k, v) for k, v in q if k != 'token'])
    to = '/' + url.path.lstrip('/') + ('?' + rest if rest else '')  # never //other.host
    # A page, not a 302: the navigation it starts is same-site, so the Strict
    # cookie goes with it even when the link was on another site or a file
    body = f'<meta http-equiv=refresh content="0; url={html.escape(to)}">'.encode()
    h.send_response(200)
    h.send_header('Set-Cookie', f'{name}={session()}; HttpOnly;' +
      (' Secure;' if h.server.tls else '') + f' SameSite=Strict; Path=/; Max-Age={MAX_AGE}')
    h.send_header('Referrer-Policy', 'no-referrer')
    h.send_header('Content-Type', 'text/html; charset=utf-8')
    h.send_header('Content-Length', str(len(body)))
    h.end_headers()
    h.wfile.write(body)
    return
  if given is None:
    bearer = h.headers.get('Authorization', '')
    if bearer.startswith('Bearer ') and valid(bearer[7:], token()): return 'bearer'
    cookies = dict(c.strip().partition('=')[::2] for c in h.headers.get('Cookie', '').split(';'))
    if valid(cookies.get(name), session()): return 'cookie'
  h.send_body(PAGE, 'text/html; charset=utf-8', 401)


def same_origin(h):
  'A browser request from a page of this server: Origin (or Referer) is its own.'
  u = urlparse(h.headers.get('Origin') or h.headers.get('Referer') or '')
  return f'{u.scheme}://{u.netloc}' == ('https://' if h.server.tls else 'http://') + h.headers.get('Host', '')
