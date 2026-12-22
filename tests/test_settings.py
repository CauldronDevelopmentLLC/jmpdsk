import json, os, shutil, tempfile, unittest
from jmpdsk.agents.claude_code import settings


class Settings(unittest.TestCase):
  def test_repair(self):
    'Hooks and status line at a path that is gone become plain jmpdsk; others stay.'
    d = tempfile.mkdtemp(prefix = 'jmpdsk-')
    self.addCleanup(shutil.rmtree, d)
    real = os.path.join(d, 'jmpdsk')
    open(real, 'w').close()
    gone = lambda c: dict(type = 'command', command = '/nonexistent/bin/jmpdsk ' + c)
    s = dict(hooks = dict(Stop = [dict(hooks = [gone('hook')])],
      PreToolUse = [dict(hooks = [dict(type = 'command', command = real + ' hook')])]),
      statusLine = gone('statusline'))
    path = os.path.join(d, 'settings.json')
    with open(path, 'w') as f: json.dump(s, f)
    old, settings.PATH = settings.PATH, path
    try: settings.setup()
    finally: settings.PATH = old
    with open(path) as f: s = json.load(f)
    self.assertEqual(s['hooks']['Stop'][0]['hooks'][0]['command'], 'jmpdsk hook')
    self.assertEqual(s['hooks']['PreToolUse'][0]['hooks'][0]['command'], real + ' hook')
    self.assertEqual(len(s['hooks']['PreToolUse']), 1)
    self.assertEqual(s['statusLine']['command'], 'jmpdsk statusline')
