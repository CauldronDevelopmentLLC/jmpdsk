'Shared state lock, change counters and small helpers.'
import json, os, threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DAY = 86400

# SSE streams wait on cond; each counter counts changes of one kind
cond = threading.Condition()
versions = dict(files = 0, workspace = 0, agents = 0, remote = 0)


def bump(*kinds):
  'Count a change and wake the streams.  Hold cond.'
  for k in kinds: versions[k] += 1
  cond.notify_all()


def read_json(path):
  try:
    with open(path) as f: return json.load(f)
  except (OSError, ValueError): return {}


def trim(v, n = 200):
  'Copy of v with long strings cut to n characters.'
  if isinstance(v, str): return v if len(v) <= n else v[:n] + '…'
  if isinstance(v, dict): return {k: trim(x, n) for k, x in v.items()}
  if isinstance(v, list): return [trim(x, n) for x in v[:50]]
  return v
