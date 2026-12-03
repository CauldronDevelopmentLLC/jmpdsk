'''Accounts: each session this server starts runs on one.  "subscription":
the Claude login; "api": the Claude API key; "openrouter": an OpenRouter
key.  The keys are named in the workspace file and read fresh each time;
never logged, stored or returned.'''
import os
from . import login
from .. import config

ACCOUNTS = 'subscription', 'api', 'openrouter'
NAMES = dict(api = 'Claude API key', openrouter = 'OpenRouter key')
# The variables that pick the CLI's account: none reach a session from the
# server's own environment, each gets only its account's
AUTH = 'ANTHROPIC_API_KEY', 'ANTHROPIC_AUTH_TOKEN', 'ANTHROPIC_BASE_URL'
# OpenRouter's Claude Code setup (openrouter.ai/docs, "Claude Code integration"):
# the CLI's model aliases go to these models
OPENROUTER = dict(ANTHROPIC_BASE_URL = 'https://openrouter.ai/api', ANTHROPIC_API_KEY = '',
  ANTHROPIC_DEFAULT_FABLE_MODEL = '~anthropic/claude-fable-latest[1m]',
  ANTHROPIC_DEFAULT_OPUS_MODEL = '~anthropic/claude-opus-latest[1m]',
  ANTHROPIC_DEFAULT_SONNET_MODEL = '~anthropic/claude-sonnet-latest[1m]',
  ANTHROPIC_DEFAULT_HAIKU_MODEL = '~anthropic/claude-haiku-latest')
inherited = {}


def setup(): inherited.update((k, os.environ.pop(k)) for k in AUTH if k in os.environ)


def configured(account):
  'Does the workspace file name a key for account ("api" or "openrouter")?'
  c, n = config('claude'), account + '_key'
  return any(c.get(n + s) for s in ('', '_env', '_file'))


def secret(account):
  'The key of account.  ValueError without one.'
  c, n = config('claude'), account + '_key'
  if c.get(n + '_env'):
    v = c[n + '_env']
    where, k = '$' + v, inherited.get(v) or os.environ.get(v)
  elif c.get(n + '_file'):
    where = c[n + '_file']
    try:
      with open(os.path.expanduser(where)) as f: k = f.read().strip()
    except OSError: k = None
  else: where, k = 'the workspace file', c.get(n)
  if not k: raise ValueError(f'No {NAMES[account]} in {where}')
  return k


def env(account):
  'The environment a session on account gets.'
  if account == 'api': return dict(ANTHROPIC_API_KEY = secret('api'))
  if account == 'openrouter': return dict(OPENROUTER, ANTHROPIC_AUTH_TOKEN = secret('openrouter'))
  return {}


def available():
  'The accounts sessions can use now.'
  return [a for a in ACCOUNTS if (login.subscribed() if a == 'subscription' else configured(a))]


def default():
  'A new session: the subscription with a login, else the first key.'
  return (available() or ['subscription'])[0]
