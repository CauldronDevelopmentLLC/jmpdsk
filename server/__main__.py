'''Serves the workspace's doc folders with live reload, the widgets, the app and
the agents API over HTTPS, to holders of the token.  See API.md.  --remote
needs the Agent SDK (.venv); bin/jmpdesk runs the server under it.'''
import argparse, os, signal, sys, threading
from . import agents, auth, remote, usage, workspace
from .handler import Handler, Server

parser = argparse.ArgumentParser(prog = 'jmpdesk', description = __doc__)
parser.add_argument('cmd', choices = ('serve', 'url', 'token'),
  help = 'serve; url: print the URL to open; token: print the token')
parser.add_argument('workspace', nargs = '?', default = '~/projects/jmpdesk.json')
parser.add_argument('--port', type = int, help = "default: the workspace's port, else 8253")
parser.add_argument('--host', default = '127.0.0.1', help = 'address to listen on; 0.0.0.0: all')
parser.add_argument('--public-name', help = 'host name in the URL and certificate')
parser.add_argument('--cert', help = 'certificate (PEM); default: a self-signed one')
parser.add_argument('--key', help = "the certificate's key (PEM)")
parser.add_argument('--http', action = 'store_true', help = 'plain HTTP, loopback only')
parser.add_argument('--insecure', action = 'store_true', help = '--http on any address')
parser.add_argument('--remote', action = 'store_true', help = 'drive Claude Code sessions')
parser.add_argument('--new', action = 'store_true', help = 'token: replace it; signs everyone out')


def main(args):
  o = parser.parse_args(args)
  if o.cmd == 'token': return print(auth.new_token() if o.new else auth.token())
  if o.http and not (o.insecure or auth.loopback(o.host)):
    sys.exit('jmpdesk: --http off loopback sends the token in the clear; add --insecure to allow it')
  if bool(o.cert) != bool(o.key): sys.exit('jmpdesk: --cert and --key go together')
  workspace.path = os.path.realpath(os.path.expanduser(o.workspace))
  workspace.load()
  port = o.port or workspace.ws.get('port', 8253)
  name = auth.public_name(o.host, o.public_name)
  if not o.http:
    cert, key = (o.cert, o.key) if o.cert else auth.self_signed([name, 'localhost', '127.0.0.1', o.host])
  line = f'jmpdesk at http{"" if o.http else "s"}://{name}:{port}/?token={auth.token()}' + \
    ('' if o.http else ' certificate SHA-256 ' + auth.fingerprint(cert))
  if o.cmd == 'url': return print(line)
  auth.header(auth.token())  # keep the hook's header file in step with the token

  server = Server((o.host, port), Handler)
  if not o.http:
    server.socket = auth.context(cert, key).wrap_socket(server.socket, server_side = True,
      do_handshake_on_connect = False)
    server.tls = True
  if o.remote: remote.enable()
  usage.load_cache()
  agents.seed()
  if remote.enabled: remote.load()
  for f in (workspace.watch, usage.tokens_loop, usage.limits_loop):
    threading.Thread(target = f, daemon = True).start()
  print(line + (' (remote)' if remote.enabled else ''), flush = True)
  # Session processes must not outlive the server: orphans keep taking
  # messages and edit files beside the next server's sessions
  if os.getpgrp() == os.getpid():
    def stop(*_):
      signal.signal(signal.SIGTERM, signal.SIG_DFL)
      os.killpg(os.getpid(), signal.SIGTERM)
    signal.signal(signal.SIGTERM, stop)
  server.serve_forever()


if __name__ == '__main__': main(sys.argv[1:])
