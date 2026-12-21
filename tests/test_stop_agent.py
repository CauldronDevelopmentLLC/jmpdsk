'Stopping a background agent of a driven session: stop_task with its agent id; stopped when the CLI reports it'
import os, sys, tempfile, unittest

tmp = tempfile.TemporaryDirectory()
os.environ['HOME'] = tmp.name
os.environ['JMPDSK_CONFIG'] = os.path.join(tmp.name, 'config')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from claude_agent_sdk import TaskUpdatedMessage
from jmpdsk.agents.claude_code import remote, sessions


class Client:
  def __init__(self): self.stopped = []
  async def stop_task(self, task_id): self.stopped.append(task_id)


class StopAgent(unittest.TestCase):
  def setUp(self):
    if not remote.loop: remote.enable()
    self.a = dict(id = 'a1e5', finished = False, stopped = False, busy = 1)
    sessions.sessions['s'] = dict(id = 's', agents = {'a1e5': self.a})
    remote.clients['s'] = self.c = Client()

  def tearDown(self):
    sessions.sessions.pop('s', None)
    remote.clients.pop('s', None)
    remote.runs.pop('s', None)

  def test_stop(self):
    self.assertEqual(remote.stop_agent(dict(id = 's', agent = 'a1e5')), (200, {}))
    self.assertEqual(self.c.stopped, ['a1e5'])
    remote.on_message('s', remote.run('s'), TaskUpdatedMessage(subtype = 'task_updated', data = {},
      task_id = 'a1e5', patch = dict(status = 'killed'), status = 'killed'))
    self.assertEqual((self.a['stopped'], self.a['busy']), (True, None))
    self.assertEqual(remote.stop_agent(dict(id = 's', agent = 'a1e5'))[0], 404)

  def test_not_driven(self):
    remote.clients.pop('s')
    self.assertEqual(remote.stop_agent(dict(id = 's', agent = 'a1e5'))[0], 404)
    self.assertEqual(remote.stop_agent(dict(id = 'x', agent = 'a1e5'))[0], 404)


if __name__ == '__main__': unittest.main()
