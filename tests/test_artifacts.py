'Archived artifacts; deleting archived sessions (JD-37)'
import os, sys, tempfile, unittest

tmp = tempfile.TemporaryDirectory()
os.environ['JMPDSK_CONFIG'] = os.path.join(tmp.name, 'config')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from jmpdsk import artifacts
from jmpdsk.agents.claude_code import remote, sessions


class Artifacts(unittest.TestCase):
  def test_archive(self):
    path = os.path.join(tmp.name, 'report.html')
    open(path, 'w').close()
    i = artifacts.add(dict(path = path, session = 's1'))[1]['id']
    self.assertIn('archived', artifacts.archive(dict(id = i))[1])
    self.assertNotIn('archived', artifacts.POST['restore'](dict(id = i))[1])
    artifacts.archive(dict(id = i))
    self.assertNotIn('archived', artifacts.add(dict(path = path, session = 's1'))[1])  # again: restored
    self.assertEqual(artifacts.archive(dict(id = 'nope'))[0], 404)
    self.assertEqual(artifacts.remove(i)[0], 200)
    self.assertNotIn(i, artifacts.items)

  def test_delete_session(self):
    sessions.ARCHIVE = os.path.join(tmp.name, 'archive')
    base = os.path.join(sessions.ARCHIVE, '-proj', 'abc')
    os.makedirs(base + '/subagents')
    open(base + '/subagents/a.jsonl', 'w').close()
    open(base + '.jsonl', 'w').close()
    self.assertEqual(remote.delete(dict(id = 'abc')), (200, {}))
    self.assertEqual(os.listdir(os.path.dirname(base)), [])
    self.assertEqual(remote.delete(dict(id = 'abc'))[0], 404)
