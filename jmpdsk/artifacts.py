'''Artifacts: files, folders and local web servers that agents publish, by
Claude session.  Registered, not copied, in DIR/artifacts.json and served at
/_a/<id>/.  cli() is the client side: jmpdsk artifact ...  See API.md.'''
import argparse, json, os, re, sys, time
from itertools import chain, count
from urllib.parse import unquote
from . import auth, client
from .core import bump, cond, read_json, versions, walk

FILE = 'artifacts.json'
NAME = re.compile(r'[a-z0-9][a-z0-9_.-]{0,63}$')
items = {}  # id -> {id, session, title, kind: file|dir|proxy, created, path, port?, archived?}
opened = []  # (open version, id) of recent open requests, for the app windows' streams
windows = [0]  # app windows listening for them


def load(): items.update((a['id'], a) for a in read_json(os.path.join(auth.DIR, FILE)) or [])
def save(): auth.write(FILE, json.dumps(list(items.values()), indent = 1))


def url(a): return f'/_a/{a["id"]}/' + (os.path.basename(a['path']) if a['kind'] == 'file' else '')
def listing(): return [dict(a, url = url(a)) for a in sorted(items.values(), key = lambda a: a['created'])]


def put(a):
  'Add or replace artifact a.  Hold cond.'
  items[a['id']] = a
  save()
  bump('artifacts')
  return 200, dict(a, url = url(a))


def add(q):
  'A file or folder.  The same path again in the same session updates its entry, archived or not.'
  path, session = os.path.realpath(q['path']), q.get('session') or 'unassigned'
  if not os.path.exists(path): return 400, dict(error = 'no such file: ' + path)
  with cond:
    old = next((a for a in items.values() if a['kind'] != 'proxy' and a['path'] == path and
      a['session'] == session), None)
    base = re.sub(r'[^a-z0-9_.-]+', '-', os.path.splitext(os.path.basename(path))[0].lower()).strip('-.')[:56] or 'artifact'
    i = old['id'] if old else next(i for i in chain([base], (f'{base}-{n}' for n in count(2)))
      if i not in items)
    return put(dict(id = i, session = session, title = q.get('title') or os.path.basename(path),
      kind = 'dir' if os.path.isdir(path) else 'file', path = path,
      created = old['created'] if old else time.time()))


def proxy(q):
  'A web server on a loopback port.  The same name again replaces it, archived or not.'
  name, port, path = q['name'], int(q['port']), '/' + q.get('path', '/').strip('/')
  if not NAME.match(name): return 400, dict(error = 'name: lower case letters, digits, "_.-"')
  if not 0 < port < 65536: return 400, dict(error = 'bad port')
  with cond:
    if items.get(name, {}).get('kind', 'proxy') != 'proxy': return 409, dict(error = name + ' is taken')
    return put(dict(id = name, session = q.get('session') or 'unassigned',
      title = q.get('title') or name, kind = 'proxy', port = port, path = path, created = time.time()))


def archive(q, on = True):
  'Archive artifact q["id"] (listed apart, still served), or restore it.'
  with cond:
    a = items.get(q['id'])
    if not a: return 404, dict(error = 'no artifact ' + q['id'])
    a = {k: v for k, v in a.items() if k != 'archived'}
    return put(dict(a, archived = time.time()) if on else a)


def remove(i):
  'Unregister artifact i, archived or not.'
  with cond:
    if not items.pop(i, None): return 404, dict(error = 'no artifact ' + i)
    save()
    bump('artifacts')
  return 200, {}


def show(q):
  "Ask every app window to show artifact q['id'] in its rightmost pane; how many listen."
  with cond:
    if q['id'] not in items: return 404, dict(error = 'no artifact ' + q['id'])
    bump('open')
    opened[:] = (opened + [(versions['open'], q['id'])])[-20:]
    return 200, dict(windows = windows[0])


POST = dict(add = add, proxy = proxy, open = show, archive = archive, restore = lambda q: archive(q, False))


def find(path):
  '(artifact, rest) for URL path /_a/<id>/<rest>; rest is None without the slash.'
  i, slash, rest = path[4:].partition('/')
  return items.get(i), rest if slash else None


def translate(a, rest):
  'The file for rest (still quoted) under file or folder artifact a, or None.'
  rest = unquote(rest or '')
  if a['kind'] == 'file': return a['path'] if rest in ('', os.path.basename(a['path'])) else None
  return a['path'] + os.path.normpath('/' + rest).rstrip('/')


def location(a, v):
  "A proxied server's redirect, into /_a/<id>/."
  for o in (f'http://127.0.0.1:{a["port"]}', f'http://localhost:{a["port"]}'):
    if v == o or v.startswith(o + '/'): v = v[len(o):] or '/'
  base = a['path'].rstrip('/')
  if v == base or v.startswith(base + '/'): return url(a) + v[len(base) + 1:]
  return v


def files():
  'Every file of the file and folder artifacts, to watch.'
  return [f for a in list(items.values()) if a['kind'] != 'proxy' for f in walk(a['path'])]


def urls_of(p):
  'URLs file p is served at under /_a/; a folder URL for its index.html too.'
  out = []
  for a in list(items.values()):
    if a['kind'] == 'file' and p == a['path']: out.append(url(a))
    elif a['kind'] == 'dir' and p.startswith(a['path'] + '/'):
      r = os.path.relpath(p, a['path'])
      out += [url(a) + r] + ([url(a) + r[:-10]] if os.path.basename(r) == 'index.html' else [])
  return out


def cli(args):
  p = argparse.ArgumentParser(prog = 'jmpdsk artifact', description = 'Publish files, folders and '
    'local web servers in jmpdsk, by Claude session.  Talks to the running server at $JMPDSK_URL, '
    'else the last one started (~/.config/jmpdsk/url).')
  sub = p.add_subparsers(dest = 'cmd', required = True)
  add_ = sub.add_parser('add', help = 'a file or folder, served at /_a/<id>/')
  add_.add_argument('path')
  px = sub.add_parser('proxy', help = 'a web server on 127.0.0.1:<port>, served at /_a/<name>/')
  px.add_argument('name')
  px.add_argument('port', type = int)
  px.add_argument('--path', default = '/', help = "the server's base path (default /)")
  for s in add_, px:
    s.add_argument('--title', help = 'shown in the app; default: the file name, or name')
    s.add_argument('--session', default = os.environ.get('CLAUDE_CODE_SESSION_ID') or 'unassigned',
      help = 'Claude session id; default: $CLAUDE_CODE_SESSION_ID, else "unassigned"')
    s.add_argument('--open', action = 'store_true', help = 'then show it in the app, as open does')
  sub.add_parser('open', help = "show one in the app windows' rightmost pane").add_argument('id')
  sub.add_parser('list', help = 'id, kind, session, title and target of each')
  sub.add_parser('archive', help = 'list one apart, still served; add or proxy again restores it').add_argument('id')
  sub.add_parser('restore', help = 'list an archived one with its session again').add_argument('id')
  sub.add_parser('remove', help = 'unregister one, archived or not; its files stay').add_argument('id')
  o = p.parse_args(args)

  if o.cmd == 'list':
    for a in client.call('GET', '/_artifacts')[1]:
      target = f'127.0.0.1:{a["port"]}{a["path"]}' if a['kind'] == 'proxy' else a['path']
      print('\t'.join((a['id'], a['kind'], a['session'], a['title'], target)))
  elif o.cmd == 'remove': client.call('DELETE', '/_artifacts/' + o.id)
  elif o.cmd in ('archive', 'restore'): client.call('POST', '/_artifacts/' + o.cmd, dict(id = o.id))
  elif o.cmd == 'open': show_cli(o.id)
  else:
    q = dict(title = o.title, session = o.session)
    q.update(dict(path = os.path.abspath(o.path)) if o.cmd == 'add' else
      dict(name = o.name, port = o.port, path = o.path))
    base, a = client.call('POST', '/_artifacts/' + o.cmd, q)
    print(a['id'], base + a['url'])
    if o.open: show_cli(a['id'])


def show_cli(i):
  n = client.call('POST', '/_artifacts/open', dict(id = i))[1]['windows']
  print(f'shown in {n} app window' + 's' * (n != 1) if n else 'no app window is open', file = sys.stderr)