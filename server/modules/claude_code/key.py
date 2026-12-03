'''The Claude API key the workspace file may name for sessions this server
starts, instead of the Claude login.  Read fresh each time; never logged,
stored or returned.'''
import os
from .. import config

KEYS = 'api_key', 'api_key_env', 'api_key_file'


def configured(): return any(config('claude').get(k) for k in KEYS)


def api_key():
  'The key, or None without one.  ValueError when the one named is missing.'
  c = config('claude')
  if c.get('api_key_env'): where, k = '$' + c['api_key_env'], os.environ.get(c['api_key_env'])
  elif c.get('api_key_file'):
    where = c['api_key_file']
    try:
      with open(os.path.expanduser(where)) as f: k = f.read().strip()
    except OSError: k = None
  else: return c.get('api_key') or None
  if not k: raise ValueError('No Claude API key in ' + where)
  return k


def env():
  'The environment a session gets: ANTHROPIC_API_KEY with a key.'
  k = api_key()
  return dict(ANTHROPIC_API_KEY = k) if k else {}
