import time, unittest
from unittest import mock
from jmpdsk.agents.claude_code import key, remote


class Models(unittest.TestCase):
  def test_newest(self):
    "Models: the account's newest answer, whatever its directory; too old: asked again."
    now, info = time.time(), lambda m: dict(models = [dict(value = 'default', resolvedModel = m)])
    infos = {('/a', 'api'): (now - 60, info('old')), ('/b', 'api'): (now, info('new')),
      ('/a', 'openrouter'): (now + 1, info('other'))}
    with mock.patch.object(key, 'default', lambda: 'api'), mock.patch.object(remote, 'infos', infos):
      self.assertEqual(remote.models('/a')[0]['model'], 'new')
      self.assertEqual(remote.info('/a'), info('old'))
      for k in infos: infos[k] = now - remote.INFO_TTL - 1, infos[k][1]
      with mock.patch.object(remote, 'info', lambda cwd: info('asked')):
        self.assertEqual(remote.models('/a')[0]['model'], 'asked')
