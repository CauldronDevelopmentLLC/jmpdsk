'''jmpdesk serve [workspace.json] [--remote] [--port N]

Serves the workspace's doc folders with live reload, the widgets, the app and
the agents API on 127.0.0.1.  See API.md.  --remote needs the Agent SDK
(.venv); bin/jmpdesk runs the server under it.'''
import os, sys, threading
from . import agents, remote, usage, workspace
from .handler import Handler, Server


def main(args):
  port = None
  if '--port' in args:
    i = args.index('--port')
    port = int(args[i + 1])
    del args[i:i + 2]
  if '--remote' in args:
    args.remove('--remote')
    remote.enable()
  if 1 < len(args) or any(a.startswith('-') for a in args): sys.exit(__doc__)
  workspace.path = os.path.realpath(os.path.expanduser(args[0] if args else '~/projects/jmpdesk.json'))
  workspace.load()
  port = port or workspace.ws.get('port', 8253)
  usage.load_cache()
  agents.seed()
  if remote.enabled: remote.load()
  for f in (workspace.watch, usage.tokens_loop, usage.limits_loop):
    threading.Thread(target = f, daemon = True).start()
  print(f'jmpdesk at http://localhost:{port}/' + (' (remote)' if remote.enabled else ''), flush = True)
  Server(('127.0.0.1', port), Handler).serve_forever()


if __name__ == '__main__': main(sys.argv[1:])
