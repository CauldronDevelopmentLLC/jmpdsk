'Exporting and importing sessions: a new cwd, round trip, artifacts, duplicates refused'
import io, json, os, shutil, sys, tarfile, tempfile, unittest

tmp = tempfile.TemporaryDirectory()
os.environ['HOME'] = tmp.name
os.environ['JMPDSK_CONFIG'] = os.path.join(tmp.name, 'config')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from jmpdsk import artifacts
from jmpdsk.agents.claude_code import remote, sessions, transfer
artifacts.save = lambda: None  # auth.DIR may be the real one if another test imported it first
# Paths fixed at import, real ones if another test imported remote first
remote.MINE = os.path.join(tmp.name, 'mine.json')
remote.QUEUE = os.path.join(tmp.name, 'queue.json')

T = os.path.realpath(tmp.name)
OLD, NEW = T + '/old/proj', T + '/new/place'


def write(path, *records):
  # Two records at least: tail_info skips the first line
  os.makedirs(os.path.dirname(path), exist_ok = True)
  with open(path, 'w') as f: f.writelines(json.dumps(r) + '\n' for r in records)


def text(path, s = None):
  if s is None:
    with open(path) as f: return f.read()
  os.makedirs(os.path.dirname(path), exist_ok = True)
  with open(path, 'w') as f: f.write(s)


def rec(cwd, text, **kw):
  return dict(type = 'user', cwd = cwd, timestamp = '2026-12-01T10:00:00Z', message = dict(content = text), **kw)


def wipe():
  'Another machine: no transcripts, project files or artifacts.'
  for d in ('.claude', 'old', 'new', 'site', '.local'): shutil.rmtree(T + '/' + d, ignore_errors = True)
  sessions.sessions.clear()
  artifacts.items.clear()


class Transfer(unittest.TestCase):
  def setUp(self):
    sessions.PROJECTS, sessions.ARCHIVE = T + '/.claude/projects', T + '/.claude/archive'
    transfer.SHARE = T + '/.local/share/jmpdsk/artifacts'
    wipe()
    a = remote.path_for(OLD, 'aaa')
    write(a, rec(OLD, f'edit {OLD}/x.py, not {OLD}2/y.py'), rec(OLD, 'hi', aiTitle = 'Live one'))
    write(a[:-6] + '/subagents/agent-1.jsonl', rec(OLD + '/app', f'in {OLD}/app'))
    b = os.path.join(sessions.ARCHIVE, remote.slug(OLD + '/sub'), 'bbb.jsonl')
    write(b, rec(OLD + '/sub', 'old work'), rec(OLD + '/sub', 'more', customTitle = 'Archived one'))
    write(remote.path_for('/other', 'ccc'), rec('/other', 'elsewhere'), rec('/other', 'more'))

  def test_round_trip(self):
    data = transfer.export(dict(cwd = OLD))
    with tarfile.open(fileobj = io.BytesIO(data)) as tar:
      m = json.load(tar.extractfile('manifest.json'))
      a = tar.extractfile('aaa.jsonl').read()
    self.assertEqual(m['root'], OLD)
    self.assertEqual({s['id']: (s['title'], s['archived']) for s in m['sessions']},
      dict(aaa = ('Live one', False), bbb = ('Archived one', True)))
    self.assertEqual(transfer.import_(dict(data = data))[0], 409)  # still here
    wipe()
    code, r = transfer.import_(dict(data = data, cwd = NEW))
    self.assertEqual(code, 200, r)
    self.assertEqual(sorted((s['id'], s['cwd']) for s in r['sessions']), [('aaa', NEW), ('bbb', NEW + '/sub')])
    p = remote.path_for(NEW, 'aaa')
    with open(p, 'rb') as f:  # OLD + '2' stays
      self.assertEqual(f.read(), a.replace(f'"{OLD}"'.encode(), f'"{NEW}"'.encode())
        .replace(f'{OLD}/'.encode(), f'{NEW}/'.encode()))
    self.assertEqual(json.loads(text(p[:-6] + '/subagents/agent-1.jsonl').split('\n')[0])['cwd'], NEW + '/app')
    b = os.path.join(sessions.ARCHIVE, remote.slug(NEW + '/sub'), 'bbb.jsonl')
    self.assertEqual(sessions.tail_info(b)['cwd'], NEW + '/sub')
    self.assertEqual(sessions.sessions['aaa']['cwd'], NEW)
    self.assertNotIn('bbb', sessions.sessions)
    code, r = transfer.import_(dict(data = data, cwd = NEW))
    self.assertEqual((code, r['error']), (409, 'Sessions exist: aaa, bbb'))

  def test_artifacts(self):
    text(OLD + '/docs/report.html', 'report')
    text(OLD + '/notes.md', 'old notes')
    text(T + '/site/index.html', 'site')
    text(OLD + '/gone.txt', 'x')
    add = lambda p, **kw: artifacts.add(dict(path = p, session = 'aaa', **kw))[1]['id']
    add(OLD + '/docs/report.html', title = 'Report')
    add(OLD + '/notes.md')
    artifacts.archive(dict(id = add(T + '/site', title = 'Site')))
    add(OLD + '/gone.txt')
    artifacts.proxy(dict(name = 'dev', port = 5173, session = 'bbb'))
    artifacts.add(dict(path = OLD + '/notes.md', session = 'ccc'))  # another session's
    os.remove(OLD + '/gone.txt')
    data = transfer.export(dict(cwd = OLD))
    m = json.load(tarfile.open(fileobj = io.BytesIO(data)).extractfile('manifest.json'))
    self.assertEqual({s['id']: sorted(a['id'] for a in s['artifacts']) for s in m['sessions']},
      dict(aaa = ['gone', 'notes', 'report', 'site'], bbb = ['dev']))
    wipe()
    text(NEW + '/notes.md', 'new notes')  # there already: kept
    code, r = transfer.import_(dict(data = data, cwd = NEW))
    self.assertEqual(code, 200, r)
    self.assertEqual(text(NEW + '/docs/report.html'), 'report')
    self.assertEqual(text(NEW + '/notes.md'), 'new notes')
    self.assertEqual(text(transfer.SHARE + '/site/index.html'), 'site')
    self.assertEqual({a['id']: (a['at'], a['kept']) for a in r['artifacts']}, dict(
      report = (NEW + '/docs/report.html', False), notes = (NEW + '/notes.md', True),
      site = (transfer.SHARE + '/site', False), dev = ('127.0.0.1:5173', False)))
    self.assertEqual([a['id'] for a in r['skipped']], ['gone'])
    got = {i: (a['session'], a['title'], 'archived' in a) for i, a in artifacts.items.items()}
    self.assertEqual(got, dict(report = ('aaa', 'Report', False), notes = ('aaa', 'notes.md', False),
      site = ('aaa', 'Site', True), dev = ('bbb', 'dev', False)))

  def test_by_id(self):
    with tarfile.open(fileobj = io.BytesIO(transfer.export(dict(ids = 'ccc')))) as tar:
      self.assertEqual(tar.getnames(), ['manifest.json', 'ccc.jsonl'])
      self.assertEqual(json.load(tar.extractfile('manifest.json'))['root'], '/other')
    self.assertRaises(LookupError, transfer.export, dict(ids = 'ccc,zzz'))


class Records(unittest.TestCase):
  def test_steered(self):
    'A message sent during a turn, recorded only as a queued_command attachment, is a user record.'
    data = b'\n'.join(json.dumps(r).encode() for r in (
      dict(type = 'attachment', timestamp = 'T', attachment = dict(type = 'queued_command', prompt = 'hi')),
      dict(type = 'attachment', attachment = dict(type = 'other'))))
    self.assertEqual(list(sessions.records(data)), [dict(type = 'user', t = 'T', message = dict(content = 'hi'))])

  def test_interrupted(self):
    'A transcript ending with an interruption is a stopped agent.'
    p = os.path.join(tmp.name, 'stopped.jsonl')
    line = lambda text: json.dumps(dict(type = 'user', message = dict(content = [dict(type = 'text', text = text)])))
    with open(p, 'w') as f: f.write(line('go') + '\n' + line('[Request interrupted by user for tool use]') + '\n')
    self.assertTrue(sessions.interrupted(p))
    with open(p, 'a') as f: f.write(line('resumed') + '\n')
    self.assertFalse(sessions.interrupted(p))
    self.assertFalse(sessions.interrupted(p + '.gone'))


if __name__ == '__main__': unittest.main()
