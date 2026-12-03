#!/usr/bin/env python3
'''One-time switch of the CAMotics docs from camotics-online/docs/serve.py to
jmpdesk.  Idempotent.

  migrate-docs.py [projects dir]      (default ~/projects)

Old URLs: / was camotics-online/docs, /jmpsaas/ was jmpsaas/design.  Now each
folder is served at its own path and the widgets at /_/.
- Docs: widgets.css, widgets.js, agents.js links → /_/; root-absolute links
  and data-decisions values → the new paths.
- progress.json: "doc" fields and decision keys → absolute paths.'''
import json, os, re, sys

projects = os.path.expanduser(sys.argv[1] if 1 < len(sys.argv) else '~/projects')
FOLDERS = ['camotics-online/docs', 'jmpsaas/design']
PROGRESS = os.path.join(projects, 'camotics-online/docs/progress.json')


def new_path(p):
  'An old docs-relative or root-absolute path as its new absolute path.'
  if p.startswith('/camotics-online/') or p.startswith('/jmpsaas/design/') or p.startswith('/_/'):
    return p
  p = p.lstrip('/')
  if p.startswith('jmpsaas/'): return '/jmpsaas/design/' + p[8:]
  return '/camotics-online/docs/' + p


def doc(text):
  text = re.sub(r'((?:href|src)=")(?:\.\./)*(widgets\.css|widgets\.js|agents\.js)"', r'\1/_/\2"', text)
  # Root-absolute links to pages or files of the old server
  text = re.sub(r'((?:href|src)=")(/(?!_/|/)[^"]*)"', lambda m: m[1] + new_path(m[2]) + '"', text)
  return re.sub(r'(data-decisions=")([^"]+)"', lambda m: m[1] + new_path(m[2]) + '"', text)


def progress(text):
  text = re.sub(r'("doc":\s*")([^"]+)"', lambda m: m[1] + new_path(m[2]) + '"', text)
  for k in json.loads(text).get('decisions', {}):
    text = text.replace(json.dumps(k) + ':', json.dumps(new_path(k)) + ':')
  return text


def rewrite(path, f):
  with open(path) as fd: old = fd.read()
  new = f(old)
  if new != old:
    with open(path, 'w') as fd: fd.write(new)
    print('changed', os.path.relpath(path, projects))


for folder in FOLDERS:
  for d, dirs, files in os.walk(os.path.join(projects, folder)):
    dirs[:] = [x for x in dirs if not x.startswith('.')]
    for name in files:
      if name.endswith('.html'): rewrite(os.path.join(d, name), doc)
rewrite(PROGRESS, progress)

# Check: every doc path in progress.json is a file
data = json.load(open(PROGRESS))
paths = [p['doc'] for p in data['projects'] if p.get('doc')] + list(data.get('decisions', {}))
for p in paths:
  if not os.path.isfile(os.path.join(projects, p.split('#')[0].lstrip('/'))): print('missing', p)
