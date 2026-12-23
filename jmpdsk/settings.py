'''The app's settings, for every session and browser, in DIR/settings.json:
macros, the message box's buttons.  See API.md.'''
import json, os, re
from . import auth
from .core import bump, cond, read_json

FILE = 'settings.json'


def load(): return dict(macros = []) | read_json(os.path.join(auth.DIR, FILE))


def macros(l):
  'The macros l [{text, icon, color}], checked.  ValueError when one is bad.'
  for m in l:
    if not (m['text'].strip() and re.fullmatch(r'[a-z0-9-]+', m['icon']) and re.fullmatch(r'#[0-9a-fA-F]{6}', m['color'])):
      raise ValueError('bad macro')
  return [{k: m[k] for k in ('text', 'icon', 'color')} for m in l]


def save(q):
  'POST /_settings {macros}: replace them.'
  new = dict(macros = macros(q['macros']))
  with cond:
    s = load() | new
    auth.write(FILE, json.dumps(s, indent = 1, ensure_ascii = False))
    bump('settings')
  return 200, s
