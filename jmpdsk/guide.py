'The agent guide: what an agent working in a jmpdsk workspace must know.'
import os
from .core import ROOT


def text():
  with open(os.path.join(ROOT, 'AGENTS.md')) as f: return f.read()
