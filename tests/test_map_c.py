'Map: import edges (Python, JS and Vue, C and C++) and folder cycles'
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from jmpdsk.map import deps

FILES = {
  'pkg/__init__.py': 'from . import a\n',
  'pkg/a.py': 'import os\nfrom .sub import b as bb, c\nfrom ..top import x\n',
  'pkg/sub/__init__.py': 'from pkg import (a,\n  sub)\n',
  'pkg/sub/b.py': 'from .. import a\n',
  'pkg/sub/c.py': '',
  'top.py': 'import pkg.sub.b, json\n',
  'tests/t.py': 'from pkg.a import thing\n  import top\n',
  'app/vite.config.js': "alias: {'@': fileURLToPath(new URL('./src', import.meta.url))}\n",
  'app/src/main.js': "import App from './App.vue'\nimport {x} from '@/lib'\nimport '@xterm/xterm'\n"
    "export * from \"./lib/util\"\nconst m = () => import('./lib/lazy.js')\nconst r = require('./x.json')\n",
  'app/src/App.vue': "<script setup>\nimport u from '../src/lib/util.ts?raw'\n</script>\n",
  'app/src/lib/index.js': "import App from '../App.vue'\n",
  'app/src/lib/util.ts': '',
  'app/src/lib/lazy.js': '',
  'app/src/x.json': '{}',
  'web/nuxt.config.js': '',
  'web/app/pages/p.vue': "import a from '~/lib/a.js'\nimport b from '~~/server/b'\n",
  'web/app/lib/a.js': '',
  'web/server/b.js': '',
  'src/x/y.cpp': '#include "y.h"\n#include <x/z.h>\n#include <vector>\n# include "../w.h"\n',
  'src/x/y.h': '', 'src/x/z.h': '', 'src/w.h': '',
  'notes.txt': 'import pkg\n'}


class Deps(unittest.TestCase):
  @classmethod
  def setUpClass(cls):
    cls.tmp = tempfile.TemporaryDirectory()
    for p, t in FILES.items():
      os.makedirs(os.path.join(cls.tmp.name, os.path.dirname(p)), exist_ok = True)
      with open(os.path.join(cls.tmp.name, p), 'w') as f: f.write(t)
    cls.out = deps.edges(cls.tmp.name, list(FILES))

  @classmethod
  def tearDownClass(cls): cls.tmp.cleanup()

  def to(self, a): return sorted(b for x, b in self.out['edges'] if x == a)

  def test_python(self):
    self.assertEqual(self.to('pkg/__init__.py'), ['pkg/a.py'])
    self.assertEqual(self.to('pkg/a.py'), ['pkg/sub/b.py', 'pkg/sub/c.py', 'top.py'])
    self.assertEqual(self.to('pkg/sub/__init__.py'), ['pkg/a.py'])  # sub itself is no edge
    self.assertEqual(self.to('pkg/sub/b.py'), ['pkg/a.py'])
    self.assertEqual(self.to('top.py'), ['pkg/sub/b.py'])
    self.assertEqual(self.to('tests/t.py'), ['pkg/a.py', 'top.py'])

  def test_js(self):
    self.assertEqual(self.to('app/src/main.js'), ['app/src/App.vue', 'app/src/lib/index.js',
      'app/src/lib/lazy.js', 'app/src/lib/util.ts', 'app/src/x.json'])
    self.assertEqual(self.to('app/src/App.vue'), ['app/src/lib/util.ts'])
    self.assertEqual(self.to('web/app/pages/p.vue'), ['web/app/lib/a.js', 'web/server/b.js'])

  def test_c(self):
    self.assertEqual(self.to('src/x/y.cpp'), ['src/w.h', 'src/x/y.h', 'src/x/z.h'])

  def test_cycles(self):
    self.assertEqual(self.out['cycles'], [['', 'pkg', 'pkg/sub'], ['app/src', 'app/src/lib']])
    self.assertEqual(deps.cycles([('a/1', 'b/1'), ('b/1', 'c/1'), ('c/1', 'a/1'), ('c/1', 'd/1'),
      ('d/1', 'e/1'), ('e/1', 'd/1'), ('1', 'a/1')]), [['a', 'b', 'c'], ['d', 'e']])

  def test_cache(self):
    p = os.path.join(self.tmp.name, 'pkg/sub/c.py')
    self.assertEqual(deps.imports(self.tmp.name, 'pkg/sub/c.py', 'py'), [])
    with open(p, 'w') as f: f.write('import top\n')
    self.assertEqual(deps.imports(self.tmp.name, 'pkg/sub/c.py', 'py'), [(0, 'top', ())])


if __name__ == '__main__': unittest.main()
