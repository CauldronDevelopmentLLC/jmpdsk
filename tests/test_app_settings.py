'Macros: saved and read back, bad ones refused (JD-95)'
import os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from jmpdsk import auth, settings


class Settings(unittest.TestCase):
  def test_macros(self):
    with tempfile.TemporaryDirectory() as d, mock.patch.object(auth, 'DIR', d):
      self.assertEqual(settings.load(), dict(macros = []))
      m = dict(text = 'Commit', icon = 'git-commit-horizontal', color = '#6ea2f2')
      self.assertEqual(settings.save(dict(macros = [m])), (200, dict(macros = [m])))
      for bad in dict(text = ' '), dict(icon = 'a"b'), dict(color = 'red'):
        self.assertRaises(ValueError, settings.save, dict(macros = [{**m, **bad}]))
      self.assertEqual(settings.load(), dict(macros = [m]))


if __name__ == '__main__': unittest.main()
