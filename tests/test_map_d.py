'Map: issues, docs and agents linked to files: python3 -m unittest tests.test_map_d'
import json, os, sys, tempfile, time, unittest

tmp = tempfile.TemporaryDirectory()
os.environ['JMPDSK_CONFIG'] = os.path.join(tmp.name, 'config')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from jmpdsk import issues, workspace
from jmpdsk.map import links

PATHS = {'app/web/components/Panel.vue', 'app/web/pages/[id].vue', 'app/src/cam.py', 'app/docs/plan.html',
  'app/docs/notes.md', 'lib/core.py'}


def write(path, text):
  os.makedirs(os.path.dirname(path), exist_ok = True)
  with open(path, 'w') as f: f.write(text)


class Links(unittest.TestCase):
  @classmethod
  def setUpClass(cls):
    workspace.path = os.path.join(tmp.name, 'ws.json')
    write(workspace.path, json.dumps(dict(repos = {'app': {'prefix': 'AP', 'sites': ['localhost:3000']},
      'lib': {}})))
    for p in PATHS: write(os.path.join(tmp.name, p), '')
    workspace.load()

  def test_issues(self):
    with issues.lock:
      issues.connect()
      new = lambda **d: issues.create(dict(project = 'app', **d), 'owner')['ref']
      a = new(title = 'Refs', refs = ['app/src/cam.py:10-20', '/app/docs/plan.html'])
      b = new(title = 'Body', body = 'See web/pages/[id].vue and lib/core.py:3. Not gone/file.py.')
      c = new(title = 'Note', anchor = dict(file = '/home/x/app/web/components/Panel.vue', components = []))
      d = new(title = 'Note', anchor = dict(components = ['Inner', 'Panel', 'App']))
      e = new(title = 'Comment')
      issues.add(issues.find(e), 'comments', dict(text = 'in `src/cam.py`'), 'owner')
      issues.add(issues.find(a), 'work', {}, 'agent', 'sid')
      f = new(title = 'Closed', body = 'lib/core.py')
      issues.patch(issues.find(f), dict(state = 'closed', resolution = 'completed'), 'owner')
      new(title = 'Nothing', body = 'no files')
    self.assertEqual(links.issues(PATHS), [
      dict(id = a, title = 'Refs', status = 'doing', files = ['app/docs/plan.html', 'app/src/cam.py']),
      dict(id = b, title = 'Body', status = 'todo', files = ['app/web/pages/[id].vue', 'lib/core.py']),
      dict(id = c, title = 'Note', status = 'todo', files = ['app/web/components/Panel.vue']),
      dict(id = d, title = 'Note', status = 'todo', files = ['app/web/components/Panel.vue']),
      dict(id = e, title = 'Comment', status = 'todo', files = ['app/src/cam.py'])])

  def test_docs(self):
    write(os.path.join(tmp.name, 'app/docs/plan.html'),
      '<a href="/lib/core.py">x</a> <code>app/src/cam.py:5</code> <a href="../web/pages/[id].vue">'
      ' <a href="plan.html">self</a> <a href="/app/docs/plan.html">self</a>')
    write(os.path.join(tmp.name, 'app/docs/notes.md'), 'Nothing here.')
    self.assertEqual(links.docs(PATHS), [dict(doc = 'app/docs/plan.html',
      files = ['app/src/cam.py', 'app/web/pages/[id].vue', 'lib/core.py'])])

  def test_agents(self):
    t = time.time()
    s = dict(id = 's1', cwd = os.path.join(tmp.name, 'app'), title = 'Work', state = 'working', last = t)
    old = dict(s, id = 's0', last = t - 2 * 86400)
    links.touched(s, os.path.join(tmp.name, 'app/src/cam.py'), 'read', t)
    links.touched(s, os.path.join(tmp.name, 'app/src/cam.py'), 'edit', t + 1)
    links.touched(s, os.path.join(tmp.name, 'lib/core.py'), 'edit', t)
    links.touched(s, 'web/pages/[id].vue', 'read', t)  # relative to the cwd
    links.touched(s, '/etc/hosts', 'read', t)
    links.touched(old, os.path.join(tmp.name, 'lib/core.py'), 'read', t)
    self.assertEqual(links.agents(PATHS - {'lib/core.py'}), [dict(session = 's1', title = 'Work', run = True,
      files = {'app/src/cam.py': dict(read = int(t), edit = int(t) + 1), 'app/web/pages/[id].vue': dict(read = int(t))})])
    self.assertEqual(set(links.seen), {'s1'})


if __name__ == '__main__': unittest.main()
