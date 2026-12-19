'''Export and import sessions, to move them to another machine or folder.

An export is a .tar.gz: manifest.json (version, root: the folder exported
or the sessions' common folder, and each session's id, title, cwd, whether
it was archived and its artifacts' entries), then each session's transcript
<id>.jsonl and its folder <id>/ (subagents, tool results), and each file or
folder artifact's contents in artifacts/<artifact id>/.  An import puts the
sessions under the slug of their new cwd, root moved to a new folder, and
rewrites the paths under the old root in their files, so they list and
resume there; it restores and registers their artifacts.'''
import glob, io, json, os, re, tarfile
from . import remote, sessions
from ... import artifacts
from ...core import cond

VERSION = 1
ID = re.compile(r'[\w-]+')
SHARE = os.path.expanduser('~/.local/share/jmpdsk/artifacts')  # artifacts from outside the root
plain = lambda t: t if t.isfile() or t.isdir() else None  # no links or devices


def inside(path, root): return path == root or path.startswith(root.rstrip('/') + '/')


def transcripts(sid = '*'):
  'Transcripts of session sid, or of all: (path, archived).'
  return [(p, a) for d, a in ((sessions.PROJECTS, False), (sessions.ARCHIVE, True))
    for p in glob.glob(d + '/*/' + sid + '.jsonl')]


def export(q):
  '''GET export?ids=A,B&cwd=DIR: sessions ids, and with cwd every session in
  DIR or below, live and archived, as a .tar.gz.'''
  ids = [i for i in q.get('ids', '').split(',') if i]
  root = q.get('cwd') and os.path.realpath(q['cwd'])
  if not ids and not root: raise ValueError('No sessions given')
  if not all(ID.fullmatch(i) for i in ids): raise ValueError('Bad session id')
  # A slug is not unique: the cwd decides
  prefix = root and remote.slug(root)
  pick = {}
  for p, arch in transcripts():
    sid, info = os.path.basename(p)[:-6], None
    if sid not in ids:
      if not root or not os.path.basename(os.path.dirname(p)).startswith(prefix): continue
      info = sessions.tail_info(p)
      if not inside(info.get('cwd', ''), root): continue
    pick.setdefault(sid, (p, arch, info or sessions.tail_info(p)))
  missing = [i for i in ids if i not in pick]
  if missing: raise LookupError('No session ' + ', '.join(missing))
  if not pick: raise LookupError('No sessions in ' + root)
  if not all(info.get('cwd') for _, _, info in pick.values()): raise ValueError('A session without a cwd')
  # Its artifacts, its agents' too: they have the session's id
  with cond: arts = [dict(a) for a in artifacts.items.values() if a['session'] in pick]
  for a in arts: a['missing'] = a['kind'] != 'proxy' and not os.path.exists(a['path'])
  ss = [dict(id = sid, title = info['title'], cwd = info['cwd'], archived = arch,
    artifacts = [{k: v for k, v in a.items() if k != 'session'} for a in arts if a['session'] == sid])
    for sid, (_, arch, info) in pick.items()]
  m = dict(version = VERSION, root = root or os.path.commonpath([s['cwd'] for s in ss]), sessions = ss)
  buf = io.BytesIO()
  with tarfile.open(fileobj = buf, mode = 'w:gz') as tar:
    data = json.dumps(m, indent = 1).encode()
    t = tarfile.TarInfo('manifest.json')
    t.size = len(data)
    tar.addfile(t, io.BytesIO(data))
    for sid, (p, _, _) in pick.items():
      tar.add(p, sid + '.jsonl')
      if os.path.isdir(p[:-6]): tar.add(p[:-6], sid, filter = plain)
    for a in arts:
      if a['kind'] != 'proxy' and not a['missing']:
        tar.add(a['path'], 'artifacts/' + a['id'] + ('/' + os.path.basename(a['path'])) * (a['kind'] == 'file'),
          filter = plain)
  return buf.getvalue()


def import_(q):
  '''POST import?cwd=NEW, the export as the body: its sessions with their
  root moved to NEW (default: where it was), archived if they were.  Refuses
  session ids that exist here.  A file or folder artifact goes to its path
  moved likewise, if under the root, else to SHARE/<id>/; a file already
  there is kept and registered.  Proxies are registered as they were.'''
  try:
    tar = tarfile.open(fileobj = io.BytesIO(q['data']), mode = 'r:gz')
    m = json.load(tar.extractfile('manifest.json'))
    old, ss = m['root'], {s['id']: s for s in m['sessions']}
  except (tarfile.TarError, OSError, KeyError, TypeError, ValueError):
    return 400, dict(error = 'Not a session export')
  if m.get('version') != VERSION: return 400, dict(error = f'Export version {m.get("version")}, not {VERSION}')
  arts = {a['id']: dict(a, session = s['id']) for s in ss.values() for a in s.get('artifacts', [])}
  if not all(ID.fullmatch(i) for i in ss) or not all(artifacts.NAME.match(i) for i in arts):
    return 400, dict(error = 'Bad session or artifact id')
  new = os.path.realpath(os.path.expanduser(q['cwd'])) if q.get('cwd') else old
  with cond: dup = [i for i in ss if i in sessions.sessions or transcripts(i)]
  if dup: return 409, dict(error = 'Sessions exist: ' + ', '.join(dup))
  for s in ss.values():
    if inside(s['cwd'], old): s['cwd'] = new + s['cwd'][len(old):]
    s['path'] = remote.path_for(s['cwd'], s['id'])
    if s['archived']: s['path'] = os.path.join(sessions.ARCHIVE, os.path.relpath(s['path'], sessions.PROJECTS))
  for a in arts.values():
    if a['kind'] == 'proxy' or a['missing']: continue
    p, d = a['path'], os.path.join(SHARE, a['id'])
    a['dest'] = new + p[len(old):] if inside(p, old) else os.path.join(d, os.path.basename(p)) \
      if a['kind'] == 'file' else d
    a['kept'] = os.path.exists(a['dest'])
  members = []  # (member, path, a session's: its paths rewritten)
  for t in tar.getmembers():
    parts = t.name.split('/')
    if t.name == 'manifest.json' or t.isdir(): continue
    s = ss.get(parts[0].removesuffix('.jsonl'))
    a = parts[0] == 'artifacts' and len(parts) > 2 and arts.get(parts[1])
    if not (a and 'dest' in a or s) or '..' in parts or not t.isfile():
      return 400, dict(error = 'Unexpected in the export: ' + t.name)
    if s: members.append((t, os.path.join(os.path.dirname(s['path']), t.name), True))
    elif not a['kept']:
      members.append((t, a['dest'] if a['kind'] == 'file' else os.path.join(a['dest'], *parts[2:]), False))
  # Paths under old, not inside a longer name
  pat = re.compile(rb'(?<![\w./-])' + re.escape(old.encode()) + rb'(?![\w.-])')
  for a in arts.values():
    if a['kind'] == 'dir' and 'dest' in a and not a['kept']: os.makedirs(a['dest'])
  for t, path, ours in members:
    data = tar.extractfile(t).read()
    if ours and new != old: data = pat.sub(lambda _: new.encode(), data)
    os.makedirs(os.path.dirname(path), exist_ok = True)
    with open(path, 'wb') as f: f.write(data)
    os.utime(path, (t.mtime, t.mtime))
  with cond:
    for s in ss.values():
      if s['archived']: continue
      x = sessions.session(s['id'], s['path'], os.path.getmtime(s['path']))
      x.update(started = sessions.first_time(s['path']) or x['last'], state = 'ended', keep = True,
        **sessions.context_of(s['path']))
      remote.own(s['id'])  # listed after a restart however old
    remote.changed(True)
  done, skipped = [], []
  for a in arts.values():
    if a['missing']: code, r = 404, dict(error = 'missing when exported: ' + a['path'])
    elif a['kind'] != 'proxy':
      code, r = artifacts.add(dict(path = a['dest'], session = a['session'], title = a['title']))
    elif a['id'] in artifacts.items: code, r = 409, dict(error = a['id'] + ' is taken')
    else: code, r = artifacts.proxy(dict(name = a['id'], port = a['port'], path = a['path'],
      session = a['session'], title = a['title']))
    if code != 200:
      skipped.append(dict(id = a['id'], title = a['title'], why = r['error']))
      continue
    if a.get('archived'): artifacts.archive(dict(id = r['id']))
    done.append(dict(id = r['id'], title = a['title'], kind = a['kind'], kept = a.get('kept', False),
      at = a['dest'] if 'dest' in a else f'127.0.0.1:{a["port"]}'))
  return 200, dict(sessions = [dict(id = s['id'], title = s['title'], cwd = s['cwd'],
    archived = s['archived']) for s in ss.values()], artifacts = done, skipped = skipped)
