'''Serves the workspace's repos with live reload, the widgets, the app and
the agents API over HTTPS, to holders of the token.  See API.md.'''
import argparse, glob, os, signal, sys, threading
from . import agents, approvals, artifacts, auth, client, guide, issues, terminals, workspace
from .core import RESTART, restart
from .handler import Handler, Server

parser = argparse.ArgumentParser(prog = 'jmpdsk', description = __doc__)
parser.add_argument('cmd', choices = ('serve', 'url', 'token', 'guide', 'artifact', 'issue', 'hook',
  'status', 'statusline', 'account', 'session', 'restart'),
  help = 'serve; url: print the URL to open; token: print the token; guide: print the agent '
  'guide; artifact: publish files and local web servers (jmpdsk artifact --help); issue: the '
  "workspace's issues (jmpdsk issue --help); hook: "
  'Claude Code hook command; status "<name>" "<line>": post a status line; statusline: '
  'Claude Code statusLine command; account, session: accounts and sessions of the server '
  '(jmpdsk session --help); restart: restart the running server (API.md: POST /_restart)')
parser.add_argument('workspace', nargs = '?', help = 'the workspace file: JSON, '
  'usually <name>.jmpdsk; default: the one *.jmpdsk here')
parser.add_argument('--port', type = int, help = "default: the workspace's port, else 8253")
parser.add_argument('--host', default = '127.0.0.1', help = 'address to listen on; 0.0.0.0: all')
parser.add_argument('--public-name', help = 'host name in the URL and certificate')
parser.add_argument('--cert', help = 'certificate (PEM); default: a self-signed one')
parser.add_argument('--key', help = "the certificate's key (PEM)")
parser.add_argument('--http', action = 'store_true', help = 'plain HTTP, loopback only')
parser.add_argument('--http-port', type = int, help = 'also serve plain HTTP on 127.0.0.1 at this port')
parser.add_argument('--insecure', action = 'store_true', help = '--http on any address')
parser.add_argument('--new', action = 'store_true', help = 'token: replace it; signs everyone out')
parser.add_argument('--yes', '-y', action = 'store_true', help = 'restart: even with sessions working')


def find():
  'The default workspace file: the one *.jmpdsk here.'
  l = glob.glob('*.jmpdsk')
  if len(l) != 1: sys.exit(f'jmpdsk: {len(l) or "no"} *.jmpdsk here: name the workspace file')
  return l[0]


def main(args = None):
  args = sys.argv[1:] if args is None else args
  if args[:1] == ['artifact']: return artifacts.cli(args[1:])
  if args[:1] == ['issue']: return issues.cli(args[1:])
  if args[:1] in (['account'], ['session']): return client.cli(args)
  if args[:1] in (['hook'], ['statusline']): return getattr(client, args[0])()
  if args[:1] == ['status']:
    if len(args) != 3: sys.exit('usage: jmpdsk status "<name>" "<line>"')
    return client.status(*args[1:])
  o = parser.parse_args(args)
  if o.cmd == 'guide': return print(guide.text(), end = '')
  if o.cmd == 'token': return print(auth.new_token() if o.new else auth.token())
  if o.cmd == 'restart': return client.restart(o.yes)
  if o.http and not (o.insecure or auth.loopback(o.host)):
    sys.exit('jmpdsk: --http off loopback sends the token in the clear; add --insecure to allow it')
  if bool(o.cert) != bool(o.key): sys.exit('jmpdsk: --cert and --key go together')
  workspace.path = os.path.realpath(os.path.expanduser(o.workspace or find()))
  try: workspace.load()
  except ValueError as e: sys.exit('jmpdsk: ' + str(e))
  port = o.port or workspace.ws.get('port', 8253)
  name = auth.public_name(o.host, o.public_name)
  if not o.http:
    cert, key = (o.cert, o.key) if o.cert else auth.self_signed([name, 'localhost', '127.0.0.1', o.host])
  url = f'http{"" if o.http else "s"}://{name}:{port}'
  line = f'jmpdsk at {url}/?token={auth.token()}' + \
    ('' if o.http else ' certificate SHA-256 ' + auth.fingerprint(cert))
  if o.http_port: line += f'\njmpdsk at http://localhost:{o.http_port}/?token={auth.token()}'
  if o.cmd == 'url': return print(line)

  issues.claim()
  server = Server((o.host, port), Handler)
  if not o.http:
    server.socket = auth.context(cert, key).wrap_socket(server.socket, server_side = True,
      do_handshake_on_connect = False)
    server.tls, server.cert = True, cert
  local = o.http_port and Server(('127.0.0.1', o.http_port), Handler)
  # Clients find this server: the sessions and terminals it starts by
  # $JMPDSK_URL, others by the url file (the last server started wins)
  os.environ['JMPDSK_URL'] = auth.write('url', url)
  agents.setup()
  artifacts.load()
  approvals.setup()
  terminals.resume()  # before a browser connects: their tabs find them
  threading.Thread(target = workspace.watch, daemon = True).start()
  if local: threading.Thread(target = local.serve_forever, daemon = True).start()
  print(line, flush = True)
  # Session processes must not outlive the server: orphans keep taking
  # messages and edit files beside the next server's sessions
  if os.getpgrp() == os.getpid(): signal.signal(signal.SIGTERM, lambda *_: stop())
  threading.Thread(target = server.serve_forever, daemon = True).start()
  restart.wait()
  stop(RESTART)


def stop(code = None):
  '''End the server's process group (its sessions), if it leads one, and the
  server: by SIGTERM, else exiting with code.  Terminals hang up with it.'''
  signal.signal(signal.SIGTERM, signal.SIG_IGN if code else signal.SIG_DFL)
  if os.getpgrp() == os.getpid(): os.killpg(os.getpid(), signal.SIGTERM)
  if code: os._exit(code)  # os._exit: no wait for the threads


if __name__ == '__main__': main()
