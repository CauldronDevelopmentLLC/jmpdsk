'''The app's settings, for every session and browser, in DIR/settings.json:
macros, the message box's buttons; sites, the outside ones each page may load
from (pages.py).  See API.md.'''
import json, os, re
from . import auth
from .core import bump, cond, read_json

FILE = 'settings.json'


def load(): return dict(macros = [], sites = {}) | read_json(os.path.join(auth.DIR, FILE))


def macros(l):
  'The macros l [{text, icon, color}], checked.  ValueError when one is bad.'
  for m in l:
    if not (m['text'].strip() and re.fullmatch(r'[a-z0-9-]+', m['icon']) and re.fullmatch(r'#[0-9a-fA-F]{6}', m['color'])):
      raise ValueError('bad macro')
  return [{k: m[k] for k in ('text', 'icon', 'color')} for m in l]


def sites(d):
  'The sites d {page: [origin, or * for any]}, checked.  ValueError when one is bad.'
  for p, l in d.items():
    if not (p.startswith('/') and all(s == '*' or re.fullmatch(r'https?://[a-z0-9.-]+(:\d+)?', s) for s in l)): raise ValueError('bad site')
  return {p: l for p, l in d.items() if l}


CHECKS = dict(macros = macros, sites = sites)


def save(q):
  'POST /_settings {macros?, sites?}: replace those given.'
  new = {k: CHECKS[k](v) for k, v in q.items()}
  with cond:
    s = load() | new
    auth.write(FILE, json.dumps(s, indent = 1, ensure_ascii = False))
    bump('settings')
  return 200, s
