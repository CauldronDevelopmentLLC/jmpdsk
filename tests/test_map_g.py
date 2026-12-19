'Map: /_map end to end on a tiny workspace, and the map counter on edits and commits'
import json, os, subprocess, sys, tempfile, time, unittest

tmp = tempfile.TemporaryDirectory()
os.environ['JMPDSK_CONFIG'] = os.path.join(tmp.name, 'config')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from jmpdsk import issues, map, workspace
from jmpdsk.core import cond, versions
from jmpdsk.map import links

ROOT = os.path.join(tmp.name, 'app')
ENV = dict(os.environ, GIT_AUTHOR_NAME = 't', GIT_AUTHOR_EMAIL = 't@t', GIT_COMMITTER_NAME = 't',
  GIT_COMMITTER_EMAIL = 't@t')


def write(path, text):
  path = os.path.join(ROOT, path)
  os.makedirs(os.path.dirname(path), exist_ok = True)
  with open(path, 'w') as f: f.write(text)


def commit(fs):
  for p, text in fs.items(): write(p, text)
  for a in ('add', '-A'), ('commit', '-q', '--allow-empty', '-m', 'c'):
    subprocess.run(['git', *a], cwd = ROOT, env = ENV, check = True)


def bumped(v, wait = 3):
  'Whether the map counter passes v within wait seconds.'
  end = time.time() + wait
  while versions['map'] == v and time.time() < end: time.sleep(.02)
  return versions['map'] != v


class Map(unittest.TestCase):
  @classmethod
  def setUpClass(cls):
    workspace.path = os.path.join(tmp.name, 'ws.json')
    with open(workspace.path, 'w') as f: json.dump(dict(repos = {'app': {}}), f)
    workspace.load()
    subprocess.run(['git', 'init', '-q', ROOT], check = True)
    for n in range(5):  # code and golden files that change together
      commit({'src/a.py': f'from lib import c\n# {n}\n', 'src/b.py': f'# {n}\n', 'tests/golden/x.nc': f'G0 X{n}\n',
        'tests/golden/y.nc': f'G0 Y{n}\n'})
    commit({'lib/c.py': 'from src import b\n', 'docs/plan.md': 'See src/a.py.\n'})
    write('new.py', '')
    with issues.lock:
      issues.connect()
      cls.x = issues.create(dict(project = 'app', title = 'Fix a', body = 'In src/a.py'), 'owner')['ref']
      y = issues.create(dict(project = 'app', title = 'Fix b', body = 'In app/src/b.py'), 'owner')['ref']
      issues.patch(issues.find(cls.x), dict(depends = [y]), 'owner')
      issues.add(issues.find(y), 'work', {}, 'agent', 'sid')
      cls.y = y

  def test_build(self):
    m = map.build({})
    fs = {f['path']: f for f in m['files']}
    self.assertEqual(m['repos'][0]['key'], 'app')
    self.assertRegex(m['repos'][0]['head'], '^[0-9a-f]{40}$')
    self.assertEqual(fs['app/tests/golden/x.nc']['class'], 'data')
    self.assertEqual(m['bulk'], ['asset', 'data', 'generated'])
    self.assertEqual(fs['app/src/a.py']['churn']['commits'], 5)
    self.assertNotIn('churn', fs['app/new.py'])
    self.assertEqual({(e['from'], e['to']) for e in m['deps']}, {('app/src/a.py', 'app/lib/c.py'),
      ('app/lib/c.py', 'app/src/b.py')})
    self.assertEqual(m['cycles'], [['app/lib', 'app/src']])
    self.assertEqual([(c['a'], c['b']) for c in m['coupling']], [('app/src/a.py', 'app/src/b.py')])
    self.assertEqual(m['docs'], [dict(doc = 'app/docs/plan.md', files = ['app/src/a.py'])])
    self.assertEqual({i['id']: (i['status'], i['files']) for i in m['issues']},
      {self.x: ('blocked', ['app/src/a.py']), self.y: ('doing', ['app/src/b.py'])})

  def test_live(self):
    map.POLL, map.streams = .02, 1
    map.build({})
    v = versions['map']
    self.assertFalse(bumped(v, .2))
    write('src/b.py', '# edited\n')
    self.assertTrue(bumped(v))
    v = versions['map']
    self.assertFalse(bumped(v, .2))  # once until the next build
    map.build({})
    self.assertFalse(bumped(v, .2))
    commit({})  # HEAD alone moves
    self.assertTrue(bumped(v))
    # An agent's touch: the agents part only
    map.build({})
    v, c = versions['map'], dict(map.counts)
    t = time.time()
    s = dict(id = 's1', cwd = ROOT, title = 'Work', state = 'working', last = t)
    with cond: links.touched(s, 'src/a.py', 'edit', t)
    self.assertTrue(bumped(v))
    self.assertEqual(map.counts, dict(c, agents = c['agents'] + 1))
    self.assertEqual(map.build(dict(part = ['agents'])), dict(agents = [dict(session = 's1', title = 'Work',
      run = True, files = {'app/src/a.py': dict(edit = int(t))})]))
    # No listening window: idle
    map.streams, v = 0, versions['map']
    write('src/b.py', '# again\n')
    self.assertFalse(bumped(v, .2))
    map.streams = 1
    self.assertTrue(bumped(v))

if __name__ == '__main__': unittest.main()
