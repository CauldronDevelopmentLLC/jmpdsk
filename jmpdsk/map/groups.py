'''The map's groups and hidden folders and files, saved beside the issues
store (.jmpdsk/map.json) so every window sees them and they survive restarts:

  {"groups": [{"dir": "cbang/src", "name": "vendor", "kids": ["boost", "sqlite3.c"],
               "hidden": true}],
   "hidden": ["cbang/src/re2"]}

A group names siblings (kids) of folder dir; hidden leaves them off the map.
hidden (top level): folders and files left off the map.'''
import json, os
from .. import issues
from ..core import read_json


def path(): return os.path.join(issues.folder(), 'map.json')


def load():
  d = read_json(path())
  return dict(groups = d.get('groups', []), hidden = d.get('hidden', []))


def save(q):
  'Replace them with q, checked; ValueError if malformed.'
  strs = lambda l: isinstance(l, list) and all(isinstance(s, str) and s for s in l)
  d = dict(groups = [dict(dir = g['dir'], name = g['name'].strip(), kids = g['kids'], hidden = g.get('hidden') is True)
    for g in q['groups']], hidden = q['hidden'])
  if not (strs(d['hidden']) and all(isinstance(g['dir'], str) and g['name'] and g['kids'] and strs(g['kids'])
      for g in d['groups'])): raise ValueError('bad groups')
  os.makedirs(issues.folder(), exist_ok = True)
  with open(path() + '.tmp', 'w') as f: json.dump(d, f, indent = 1)
  os.replace(path() + '.tmp', path())
  return d
