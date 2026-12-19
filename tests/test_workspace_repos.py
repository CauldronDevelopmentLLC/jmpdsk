'Adding and removing repos: the workspace file rewritten, its other keys and order kept'
import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from jmpdsk import workspace


class Repos(unittest.TestCase):
  def setUp(self):
    self.tmp = tempfile.TemporaryDirectory()
    root = self.tmp.name
    for d in 'alpha', 'big-tool', 'other', '.jmpdsk': os.mkdir(os.path.join(root, d))
    open(os.path.join(root, 'notes.txt'), 'w').close()
    workspace.path = os.path.join(root, 'ws.jmpdsk')
    self.write(dict(title = 'T', repos = {'alpha': {'prefix': 'BT'}}, port = 1))
    workspace.load()

  def tearDown(self): self.tmp.cleanup()

  def write(self, d):
    with open(workspace.path, 'w') as f: json.dump(d, f)

  def read(self):
    with open(workspace.path) as f: return f.read()

  def test_folders(self): self.assertEqual(workspace.folders(), ['alpha', 'big-tool', 'other'])

  def test_add(self):
    self.assertEqual(workspace.add_repo(dict(name = 'other', sites = ['a.org'])), (200, dict(name = 'other')))
    self.assertEqual(workspace.add_repo(dict(name = 'big-tool', prefix = 'BIG')), (200, dict(name = 'big-tool')))
    d = json.loads(self.read())
    self.assertEqual(list(d), ['title', 'repos', 'port'])
    self.assertEqual(d['repos'], {'alpha': {'prefix': 'BT'}, 'other': {'sites': ['a.org']}, 'big-tool': {'prefix': 'BIG'}})
    self.assertIn('\n  "title"', self.read())
    self.assertFalse(os.path.exists(workspace.path + '.tmp'))

  def test_add_refused(self):
    before = self.read()
    for q, code in [(dict(name = 'alpha'), 409), (dict(name = 'nope'), 404), (dict(name = '.jmpdsk'), 404),
        (dict(name = 'notes.txt'), 404), (dict(name = '../x'), 404), (dict(name = 'big-tool'), 409),
        (dict(name = 'other', prefix = 'bad-1'), 400)]:
      self.assertEqual(workspace.add_repo(q)[0], code, q)
    self.assertEqual(self.read(), before)
    self.assertRaises(ValueError, workspace.add_repo, dict(name = 'other', sites = 'a.org'))

  def test_edit(self):
    workspace.add_repo(dict(name = 'other', prefix = 'OT'))
    for q, code in [(dict(name = 'nope'), 404), (dict(name = 'other', prefix = 'BT'), 409),
        (dict(name = 'other', prefix = 'x'), 400)]:
      self.assertEqual(workspace.edit_repo(q)[0], code, q)
    self.assertEqual(workspace.edit_repo(dict(name = 'alpha', prefix = 'BT', sites = ['a.org']))[0], 200)
    self.assertEqual(workspace.edit_repo(dict(name = 'other', sites = ['b.org'])), (200, dict(name = 'other')))
    self.assertEqual(json.loads(self.read())['repos'], {'alpha': {'prefix': 'BT', 'sites': ['a.org']},
      'other': {'sites': ['b.org']}})

  def test_remove(self):
    self.assertEqual(workspace.remove_repo(dict(name = 'nope'))[0], 404)
    self.assertEqual(workspace.remove_repo(dict(name = 'alpha')), (200, dict(name = 'alpha')))
    self.assertEqual(json.loads(self.read()), dict(title = 'T', repos = {}, port = 1))
    self.assertTrue(os.path.isdir(os.path.join(self.tmp.name, 'alpha')))
    workspace.load()
    self.assertEqual(workspace.repos, {})


if __name__ == '__main__': unittest.main()
