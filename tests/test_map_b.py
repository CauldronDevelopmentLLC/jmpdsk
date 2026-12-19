'Map: churn follows renames over living files; coupling skips large commits; cache by HEAD'
import os, subprocess, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from jmpdsk.map import history

T = 1700000000


class History(unittest.TestCase):
  def setUp(self):
    self.tmp = tempfile.TemporaryDirectory()
    self.root, self.t = self.tmp.name, T
    self.git('init', '-q')
    history.cache.clear()

  def tearDown(self): self.tmp.cleanup()

  def git(self, *a):
    env = dict(os.environ, GIT_AUTHOR_DATE = f'@{self.t} +0000', GIT_COMMITTER_DATE = f'@{self.t} +0000',
      GIT_AUTHOR_NAME = 't', GIT_AUTHOR_EMAIL = 't@t', GIT_COMMITTER_NAME = 't', GIT_COMMITTER_EMAIL = 't@t')
    subprocess.run(['git', '-C', self.root, *a], check = True, capture_output = True, env = env)

  def commit(self, write = {}, mv = {}, rm = ()):
    'Writes, moves and removes files and commits them, a day after the last commit.'
    for p, text in write.items():
      with open(os.path.join(self.root, p), 'w') as f: f.write(text)
    for a, b in mv.items(): self.git('mv', a, b)
    if rm: self.git('rm', '-q', *rm)
    self.git('add', '-A')
    self.t += 86400
    self.git('commit', '-q', '-m', 'c')

  def test_head(self):
    self.assertIsNone(history.head(self.root))
    self.assertEqual(history.churn(self.root, 0), {})
    self.commit({'a.py': '1\n'})
    self.assertRegex(history.head(self.root), '^[0-9a-f]{40}$')

  def test_churn(self):
    body = ''.join(f'line {i}\n' for i in range(20))
    self.commit({'a.py': body, 'gone.py': 'x\n'})
    self.commit({'a.py': body + 'more\n'})
    self.commit(mv = {'a.py': 'b.py'})        # a pure rename is no change
    self.commit({'b.py': body}, rm = ['gone.py'])
    self.commit({'gone.py': 'new\n'})             # a new file at a dead path
    c = history.churn(self.root, 0)
    self.assertEqual(set(c), {'b.py', 'gone.py'})
    self.assertEqual(c['b.py'], dict(commits = 3, added = 21, deleted = 1, last = T + 4 * 86400))
    self.assertEqual(c['gone.py']['commits'], 1)
    self.assertEqual(history.churn(self.root, T + 3 * 86400)['b.py']['commits'], 1)

  def test_coupling(self):
    for i in range(history.MIN): self.commit({'x.py': f'{i}\n', 'y.py': f'{i}\n', 'z.py': f'{i}\n' * (i < 1)})
    self.commit({'x.py': 'x\n'})
    self.commit({f'f{i}.py': 'f\n' for i in range(history.LARGE)} | {'x.py': 'l\n', 'y.py': 'l\n'})
    c = history.coupling(self.root, 0)
    self.assertEqual(c, [dict(a = 'x.py', b = 'y.py', n = 5, score = 0.91)])

  def test_cache(self):
    self.commit({'a.py': '1\n'})
    self.assertEqual(history.churn(self.root, 0)['a.py']['commits'], 1)
    self.commit({'a.py': '2\n'})
    self.assertEqual(history.churn(self.root, 0)['a.py']['commits'], 2)
    log = history.cache[self.root]
    history.churn(self.root, T + 86400)
    self.assertIs(history.cache[self.root], log)


if __name__ == '__main__': unittest.main()
