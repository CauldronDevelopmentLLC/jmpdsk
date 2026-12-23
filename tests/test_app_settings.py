'Macros: saved and read back, bad ones refused (JD-95)'
import os, sys, tempfile, unittest
from unittest import mock

tmp = tempfile.TemporaryDirectory()
os.environ['JMPDSK_CONFIG'] = os.path.join(tmp.name, 'config')  # before the import: auth.DIR
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from jmpdsk import auth, settings


class Settings(unittest.TestCase):
  def test_macros(self):
    with tempfile.TemporaryDirectory() as d, mock.patch.object(auth, 'DIR', d):
      self.assertEqual(settings.load(), dict(macros = [], sites = {}))
      m = dict(text = 'Commit', icon = 'git-commit-horizontal', color = '#6ea2f2')
      self.assertEqual(settings.save(dict(macros = [m])), (200, dict(macros = [m], sites = {})))
      for bad in dict(text = ' '), dict(icon = 'a"b'), dict(color = 'red'):
        self.assertRaises(ValueError, settings.save, dict(macros = [{**m, **bad}]))
      sites = {'/r/x.html': ['https://a.org'], '/r/z.html': ['*']}
      settings.save(dict(sites = {**sites, '/r/y.html': []}))
      for bad in "https://a.org; script-src *", 'a.org', 'https://a.org/x':
        self.assertRaises(ValueError, settings.save, dict(sites = {'/r/x.html': [bad]}))
      self.assertEqual(settings.load(), dict(macros = [m], sites = sites))


if __name__ == '__main__': unittest.main()
