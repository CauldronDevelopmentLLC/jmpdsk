'Shared state lock, change counters and small helpers.'
import json, os, threading

# widgets/, app/dist/ and AGENTS.md: beside the installed package, else in the tree
PKG = os.path.dirname(os.path.abspath(__file__))
ROOT = PKG if os.path.isdir(os.path.join(PKG, 'widgets')) else os.path.dirname(PKG)
DAY = 86400
RESTART = 75  # exit code: the server's supervisor (the sbx template's serve) starts it again
restart = threading.Event()  # set by POST /_restart: main() stops the server, exits with RESTART

# SSE streams wait on cond; each counter counts changes of one kind
cond = threading.Condition()
versions = dict(files = 0, workspace = 0, agents = 0, remote = 0, artifacts = 0, open = 0, issues = 0, terminals = 0,
  map = 0, settings = 0)


def bump(*kinds):
  'Count a change and wake the streams.  Hold cond.'
  for k in kinds: versions[k] += 1
  cond.notify_all()


def read_json(path):
  try:
    with open(path) as f: return json.load(f)
  except (OSError, ValueError): return {}


def walk(root):
  'Files under root (root itself if a file), without hidden folders.'
  if os.path.isfile(root): yield root
  for d, dirs, files in os.walk(root):
    dirs[:] = [x for x in dirs if not x.startswith('.') and x != '__pycache__']
    for f in files: yield os.path.join(d, f)


def trim(v, n = 200):
  'Copy of v with long strings cut to n characters.'
  if isinstance(v, str): return v if len(v) <= n else v[:n] + '…'
  if isinstance(v, dict): return {k: trim(x, n) for k, x in v.items()}
  if isinstance(v, list): return [trim(x, n) for x in v[:50]]
  return v
