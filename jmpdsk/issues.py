'''Local issues: projects, issues with their thread (events), dependencies,
refs, questions, screenshots and full-text search, in SQLite beside the
workspace file: <dir>/.jmpdsk/issues.db, screenshots in its shots/.
The server is the only writer.  The workspace's repos are the top-level
projects.  cli() is the client side: jmpdsk issue ...  See API.md and
docs/issues.html.'''
import argparse, base64, fcntl, json, os, re, sqlite3, sys, threading, time
from contextlib import contextmanager, suppress
from urllib.parse import quote, urlencode, urlparse
from . import agents, client, workspace
from .core import bump, cond, versions

STATES = ('open', 'closed')
RESOLUTIONS = ('completed', 'not planned', 'duplicate')
WORK = ('work', 'review')  # working on it {session}, ready for review {}
VALID = dict(priority = ('high', 'normal', 'low'), size = ('S', 'M', 'L', ''))
PROJECT_STATES = (None, 'paused', 'stopped', 'report', 'idea')
TEXT = ('title', 'body', 'priority', 'size', 'key')
JSON = dict(labels = list, anchor = dict, chart = dict)
FIELDS = set(TEXT) | set(JSON) | {'state', 'resolution', 'project', 'parent', 'depends', 'refs'}
# A new repo's labels: {name: (color, description)}.  "decision" is special: answering closes it.
LABELS = dict(task = ('#bfd4f2', 'Work to do'), decision = ('#d876e3', 'A choice for the owner'),
  bug = ('#d73a4a', "Something isn't working"), usability = ('#fbca04', 'Hard or confusing to use'),
  documentation = ('#0075ca', 'Improvements or additions to documentation'),
  feature = ('#a2eeef', 'New feature or request'), visual = ('#e99695', 'Looks wrong'),
  text = ('#c2e0c6', 'Wording'),
  note = ('#f9d0c4', 'Left on a page with the note tool; the screenshot shows the context'))
COLOR = '#ededed'  # of a label made by its first use
HAS = 'EXISTS (SELECT 1 FROM json_each(labels) WHERE value = ?)'  # an issue has label ?
REF = re.compile(r'([A-Z][A-Z0-9]*)-(\d+)$')
NAME = re.compile(r'[\w-]{1,64}$')
LABEL = re.compile(r'[^/,@\s]([^/,@]{0,48}[^/,@\s])?$')
ADDS = ('comments', 'questions', 'answers', 'withdrawals', 'sessions', *WORK)  # POST /_issues/<ref>/<add>
HEX = re.compile(r'#[0-9a-fA-F]{6}$')
IMAGE = re.compile(r'[\w-]{1,64}\.(png|jpg|gif|webp)$')
MAGIC = {'png': b'\x89PNG\r\n\x1a\n', 'jpg': b'\xff\xd8\xff', 'gif': b'GIF8', 'webp': b'RIFF'}
VERSION = 6
PROJECTS = '''CREATE TABLE projects(id INTEGER PRIMARY KEY, repo TEXT NOT NULL, key TEXT NOT NULL,
  parent INTEGER, prefix TEXT, title TEXT, body TEXT, doc TEXT, state TEXT, next TEXT, chart TEXT,
  sites TEXT, UNIQUE(repo, key))'''
LABELS_TABLE = 'CREATE TABLE labels(repo TEXT, name TEXT, color TEXT, description TEXT, PRIMARY KEY(repo, name))'
SCHEMA = f'''BEGIN;
{PROJECTS};
{LABELS_TABLE};
CREATE TABLE issues(id INTEGER PRIMARY KEY, repo TEXT NOT NULL, n INTEGER NOT NULL,
  project INTEGER NOT NULL, key TEXT, parent INTEGER, title TEXT NOT NULL, body TEXT,
  priority TEXT, size TEXT, labels TEXT, state TEXT, resolution TEXT, anchor TEXT, chart TEXT,
  author TEXT, created TEXT, updated TEXT, closed TEXT, UNIQUE(repo, n), UNIQUE(project, key));
CREATE TABLE deps(issue INTEGER, depends_on INTEGER, PRIMARY KEY(issue, depends_on));
CREATE TABLE refs(issue INTEGER, ref TEXT, PRIMARY KEY(issue, ref));
CREATE TABLE events(id INTEGER PRIMARY KEY, issue INTEGER NOT NULL, at TEXT, author TEXT, kind TEXT,
  data TEXT);
CREATE INDEX events_issue ON events(issue);
CREATE TABLE shots(issue INTEGER, name TEXT, created TEXT, PRIMARY KEY(issue, name));
CREATE VIRTUAL TABLE search USING fts5(title, body, comments);
PRAGMA user_version = {VERSION};
COMMIT;'''
# An issue's last work event, reopen or owner's comment, and whether it has a work event: its status()
LAST = '''(SELECT kind FROM events WHERE issue = i.id AND (kind IN ('work', 'review') OR kind = 'state' AND
    json_extract(data, '$.old') = 'closed' OR kind = 'comment' AND author = 'owner') ORDER BY at DESC, id DESC
    LIMIT 1) AS last,
  EXISTS (SELECT 1 FROM events WHERE issue = i.id AND kind IN ('work', 'review')) AS worked'''
# Row {}'s repo r, only one in the workspace: connect() clears a removed repo's prefix
REPO = 'JOIN projects r ON r.key = {}.repo AND r.parent IS NULL AND r.prefix IS NOT NULL'
STATUS = f'SELECT i.id, i.state, i.resolution, {LAST} FROM issues i'
ISSUE = f'''SELECT i.*, p.key AS pkey, r.prefix, {LAST},
  (SELECT json_extract(data, '$.session') FROM events WHERE issue = i.id AND kind = 'work'
    ORDER BY id DESC LIMIT 1) AS session,
  (SELECT count(*) FROM events WHERE issue = i.id AND kind = 'comment') AS comments,
  (SELECT count(*) FROM events q WHERE q.issue = i.id AND q.kind = 'question' AND NOT EXISTS
    (SELECT 1 FROM events a WHERE a.issue = i.id AND a.kind IN ('answer', 'withdrawn') AND
      json_extract(a.data, '$.question') = q.id)) AS questions,
  EXISTS (SELECT 1 FROM deps d JOIN issues x ON x.id = d.depends_on
    WHERE d.issue = i.id AND x.state != 'closed') AS blocked
  FROM issues i JOIN projects p ON p.id = i.project {REPO.format('i')}'''
TREE = '''WITH RECURSIVE tree(id) AS (SELECT ? UNION ALL
  SELECT p.id FROM projects p JOIN tree ON p.parent = tree.id) SELECT id FROM tree'''
UP = '''WITH RECURSIVE up(id) AS (SELECT ? UNION
  SELECT i.parent FROM issues i JOIN up ON i.id = up.id WHERE i.parent IS NOT NULL) SELECT id FROM up'''

lock = threading.RLock()  # the one connection, one request at a time
db = path = synced = None  # synced: the workspace's repos as last written
changes = []               # [(version, JSON)]: the last issues events on /_events


class Error(Exception):
  def __init__(self, msg, code = 400):
    super().__init__(msg)
    self.code = code


def folder(): return os.path.join(os.path.dirname(workspace.path), '.jmpdsk')  # the folder's, any file name


def claim():
  'Lock the store for this server while it runs, else exit.'
  global held
  os.makedirs(folder(), exist_ok = True)
  held = open(os.path.join(folder(), 'lock'), 'w')
  try: fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
  except OSError: sys.exit(f'jmpdsk: another server uses {folder()}')
def shot_file(i, name): return os.path.join(folder(), 'shots', f'{i}-{name}')
def now(): return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
def loads(s): return None if s is None else json.loads(s)


@contextmanager
def tx():
  'One transaction.  Hold lock.'
  db.execute('BEGIN IMMEDIATE')
  try: yield
  except BaseException:
    db.execute('ROLLBACK')
    raise
  db.execute('COMMIT')


def connect():
  'Open the store on first use and give the workspace repos project rows.  Hold lock.'
  global db, path, synced
  p = os.path.join(folder(), 'issues.db')
  if p != path:
    old = os.path.splitext(workspace.path)[0] + '.issues'  # where stores were once
    os.makedirs(folder(), exist_ok = True)
    if os.path.isdir(old) and not os.path.exists(p):
      for n in os.listdir(old): os.rename(os.path.join(old, n), os.path.join(folder(), n))
      os.rmdir(old)
    os.makedirs(os.path.join(folder(), 'shots'), exist_ok = True)
    db = sqlite3.connect(p, isolation_level = None, check_same_thread = False)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA journal_mode = WAL')
    v = db.execute('PRAGMA user_version').fetchone()[0]
    if not v: db.executescript(SCHEMA)
    elif v < VERSION: upgrade(v)
    path, synced = p, None
  repos = workspace.repos
  if repos != synced:
    with tx():
      db.execute('UPDATE projects SET prefix = NULL WHERE parent IS NULL')
      for k, v in repos.items():
        if db.execute('INSERT INTO projects(repo, key, title) VALUES(?, ?, ?) ON CONFLICT DO NOTHING',
          (k, k, k)).rowcount: define(k, LABELS)
        db.execute('UPDATE projects SET parent = NULL, prefix = ?, sites = ? WHERE repo = ? AND key = ?',
          (v['prefix'], json.dumps(v['sites']), k, k))
    synced = repos


def upgrade(v):
  'Bring a store of version v up to VERSION.  Hold lock.'
  with tx():
    if v < 2:  # images: names with their extension, each one an event
      db.execute("UPDATE shots SET name = name || '.png' WHERE name NOT LIKE '%.%'")
      db.execute("INSERT INTO events(issue, at, author, kind, data) SELECT issue, created, 'owner', "
        "'image', json_object('name', name) FROM shots ORDER BY created")
    if v < 3:
      # Projects per repo: keys unique in their repo
      db.execute('ALTER TABLE projects RENAME TO old')
      db.execute(PROJECTS)
      db.execute('''WITH RECURSIVE up(id, top) AS (SELECT id, id FROM old WHERE parent IS NULL
        UNION ALL SELECT o.id, up.top FROM old o JOIN up ON o.parent = up.id)
        INSERT INTO projects SELECT o.id, r.key, o.key, o.parent, o.prefix, o.title, o.body, o.doc,
          o.state, o.next, o.chart, o.sites FROM old o JOIN up ON up.id = o.id JOIN old r ON r.id = up.top''')
      db.execute('DROP TABLE old')
      # Labels replace types: the type a label, the ui-gaps import's area labels (projects now)
      # gone, unless an edit added them since
      areas = {'general', 'cam', 'ai', 'shop', 'desktop', 'research', 'questions', 'questions-w3', 'questions-w4'}
      added = {}
      for i, d in db.execute("SELECT issue, data FROM events WHERE kind = 'edit' AND "
          "json_extract(data, '$.field') = 'labels'").fetchall():
        d = json.loads(d)
        added.setdefault(i, set()).update(set(d['new'] or []) - set(d['old'] or []))
      db.execute(LABELS_TABLE)
      for r, in db.execute('SELECT key FROM projects WHERE parent IS NULL').fetchall(): define(r, LABELS)
      for i, repo, t, ls in db.execute('SELECT id, repo, type, labels FROM issues').fetchall():
        ls = list(dict.fromkeys(x for x in [t] * bool(t) + json.loads(ls or '[]')
          if x not in areas or x in added.get(i, ())))
        db.execute('UPDATE issues SET labels = ? WHERE id = ?', (json.dumps(ls), i))
        define(repo, dict.fromkeys(ls, (COLOR, '')))
      db.execute('ALTER TABLE issues DROP COLUMN type')
    if v < 4:
      # States open or closed: doing and done a work and a review event, by the last state event that
      # set them; resolutions GitHub's
      for s, kind, data in ('doing', 'work', '{"session": null}'), ('done', 'review', '{}'):
        db.execute('''INSERT INTO events(issue, at, author, kind, data) SELECT i.id, coalesce(e.at, i.updated),
          coalesce(e.author, i.author), ?, ? FROM issues i LEFT JOIN events e ON e.id = (SELECT id FROM events
          WHERE issue = i.id AND kind = 'state' AND json_extract(data, '$.new') = ? ORDER BY at DESC, id DESC
          LIMIT 1) WHERE i.state = ? ORDER BY i.id''', (kind, data, s, s))
      db.execute("UPDATE issues SET state = 'open' WHERE state IN ('doing', 'done')")
      db.execute("UPDATE issues SET resolution = CASE resolution WHEN 'fixed' THEN 'completed' "
        "WHEN 'dropped' THEN 'not planned' ELSE resolution END")
    if v < 5:  # closed: the time of the last close
      db.execute('ALTER TABLE issues ADD COLUMN closed TEXT')
      db.execute("UPDATE issues SET closed = coalesce((SELECT at FROM events WHERE issue = issues.id AND "
        "kind = 'state' AND json_extract(data, '$.new') = 'closed' ORDER BY at DESC, id DESC LIMIT 1), updated) "
        "WHERE state = 'closed'")
    if v < 6:  # the note tool's label
      for r, in db.execute('SELECT key FROM projects WHERE parent IS NULL').fetchall(): define(r, {'note': LABELS['note']})
    db.execute(f'PRAGMA user_version = {VERSION}')


def define(repo, labels):
  'Add labels {name: (color, description)} to repo, but not over its own.  In a transaction.'
  db.executemany('INSERT INTO labels VALUES(?, ?, ?, ?) ON CONFLICT DO NOTHING',
    [(repo, k, *v) for k, v in labels.items()])


def changed(**d):
  "An issues event on /_events: {ref} or {project}."
  with cond:
    bump('issues')
    changes.append((versions['issues'], json.dumps(d)))
    del changes[:-100]
    workspace.progress_changed()


# Lookups
def find(ref, code = 400, repo = None):
  'The id of issue ref: CO-12 or key@project, the project as project() finds it in repo.'
  m = REF.match(ref)
  if m: row = db.execute('SELECT i.id FROM issues i JOIN projects r ON r.key = i.repo AND r.parent IS NULL '
    'WHERE r.prefix = ? AND i.n = ?', (m[1], int(m[2]))).fetchone()
  else:
    key, _, p = ref.rpartition('@')
    row = db.execute('SELECT id FROM issues WHERE key = ? AND project = ?', (key, project(p, code, repo)['id'])) \
      .fetchone() if key else None
  if not row: raise Error('no issue ' + ref, code)
  return row[0]


def refs_of(sql, *args):
  'The refs of the issues whose ids sql selects.'
  return [r[0] for r in db.execute(f"SELECT r.prefix || '-' || i.n FROM issues i {REPO.format('i')} "
    f'WHERE i.id IN ({sql}) ORDER BY i.repo, i.n', args)]


def ref_of(i): return refs_of('?', i)[0] if i else None


def project(key, code = 400, repo = None):
  '''Project key: R/key in repo R (its key or prefix), else key in repo, else
  the only project with that key.'''
  r, _, k = key.rpartition('/')
  rows = db.execute(f"SELECT p.*, r.prefix AS rprefix FROM projects p {REPO.format('p')} "
    "WHERE p.key = ? AND ? IN ('', r.key, r.prefix)", (k, r)).fetchall()
  if len(rows) > 1: rows = [x for x in rows if x['repo'] == repo] or rows
  if not rows: raise Error(f'no project {key}', code)
  if len(rows) > 1: raise Error(f'project {key}: which one? ' + ', '.join(f'{x["rprefix"]}/{k}' for x in rows))
  return rows[0]


def repo_key(r):
  'The key of repo r, its key or prefix.'
  row = db.execute('SELECT key FROM projects WHERE parent IS NULL AND ? IN (key, prefix)', (r,)).fetchone()
  if not row: raise Error('no repo ' + r, 404)
  return row[0]


def repo_of(pid):
  'The repo (top-level project key) of project pid.'
  return db.execute('SELECT repo FROM projects WHERE id = ?', (pid,)).fetchone()[0]


def site_repo(site):
  row = db.execute('SELECT key FROM projects WHERE parent IS NULL AND '
    'EXISTS (SELECT 1 FROM json_each(sites) WHERE value = ?)', (site,)).fetchone()
  if not row: raise Error(f'no repo for site {site}', 404)
  return row[0]


# Issues
def issue(r):
  'The API form of an ISSUE row.'
  i, ref = r['id'], f'{r["prefix"]}-{r["n"]}'
  shots = db.execute('SELECT name FROM shots WHERE issue = ? ORDER BY created, name', (i,))
  e = db.execute("SELECT at, author FROM events WHERE issue = ? AND kind = 'edit' AND "
    "json_extract(data, '$.field') = 'body' ORDER BY id DESC LIMIT 1", (i,)).fetchone() or (None, None)
  return dict(ref = ref, repo = r['repo'], n = r['n'], project = r['pkey'], key = r['key'],
    parent = ref_of(r['parent']), **{k: r[k] for k in ('title', 'body', 'priority', 'size')},
    edited = e[0], editor = e[1],
    labels = loads(r['labels']), state = r['state'], resolution = r['resolution'], status = status(r),
    session = r['session'],
    anchor = loads(r['anchor']), chart = loads(r['chart']),
    depends = refs_of('SELECT depends_on FROM deps WHERE issue = ?', i),
    blocks = refs_of('SELECT issue FROM deps WHERE depends_on = ?', i),  # the issues depending on it
    refs = [x[0] for x in db.execute('SELECT ref FROM refs WHERE issue = ? ORDER BY rowid', (i,))],
    blocked = bool(r['blocked']), children = refs_of('SELECT id FROM issues WHERE parent = ?', i),
    comments = r['comments'], questions = r['questions'],
    shots = [dict(name = s[0], url = f'/_issues/{ref}/shots/{quote(s[0])}', path = shot_file(i, s[0]))
      for s in shots],
    author = r['author'], created = r['created'], updated = r['updated'], closed = r['closed'])


def status(r):
  '''The work status of a STATUS row, derived: closed is done when completed,
  else dropped; open with children is theirs, as kids_status; else review
  after a review event not followed by a work event, reopen or the owner's
  comment, else doing once worked on, else todo.'''
  if r['state'] == 'closed': return 'done' if r['resolution'] == 'completed' else 'dropped'
  kids = db.execute(STATUS + ' WHERE i.parent = ?', (r['id'],)).fetchall()
  if kids: return kids_status([status(k) for k in kids])
  return 'review' if r['last'] == 'review' else 'doing' if r['worked'] else 'todo'


def kids_status(ss):
  '''An issue's work status from its children's: all closed is done if any is,
  else dropped; else review if the rest are; doing if any is doing, in review
  or done; else todo.'''
  rest = [s for s in ss if s not in ('done', 'dropped')]
  if not rest: return 'done' if 'done' in ss else 'dropped'
  if all(s == 'review' for s in rest): return 'review'
  return 'doing' if {'doing', 'review', 'done'} & set(ss) else 'todo'


def get(i): return issue(db.execute(ISSUE + ' WHERE i.id = ?', (i,)).fetchone())


def page_of(anchor):
  try: return urlparse(anchor['page']['url']).path
  except (TypeError, KeyError): return None


def listing(q):
  'GET /_issues: {issues}, last updated first.'
  labels, q = q.get('label', []), {k: v[0] for k, v in q.items()}
  where, args = [HAS] * len(labels), list(labels)
  states = q.get('state') or 'open'
  if states != 'all':
    states = states.split(',')
    where.append(f'i.state IN ({",".join("?" * len(states))})')
    args += states
  repo = site_repo(q['site']) if q.get('site') else q.get('repo')
  if repo:
    where.append('i.repo = ?')
    args.append(repo)
  if q.get('project'):
    where.append(f'i.project IN ({TREE})')
    args.append(project(q['project'], 404, repo)['id'])
  if q.get('q'):
    where.append('i.id IN (SELECT rowid FROM search WHERE search MATCH ?)')
    args.append(q['q'])
  sql = ISSUE + (' WHERE ' + ' AND '.join(where) if where else '') + ' ORDER BY i.updated DESC, i.id DESC'
  try: rows = db.execute(sql, args).fetchall()
  except sqlite3.OperationalError as e: raise Error(f'q: {e}')
  page = q.get('page')
  if page: rows = [r for r in rows if page_of(loads(r['anchor'])) == page]
  return dict(issues = [issue(r) for r in rows])


def event(i, kind, data, author, t):
  return db.execute('INSERT INTO events(issue, at, author, kind, data) VALUES(?, ?, ?, ?, ?)',
    (i, t, author, kind, json.dumps(data))).lastrowid


def index(i):
  'Rewrite the search row of issue i.'
  title, body = db.execute('SELECT title, body FROM issues WHERE id = ?', (i,)).fetchone()
  text = '\n'.join(json.loads(r[0])['text'] for r in
    db.execute("SELECT data FROM events WHERE issue = ? AND kind = 'comment' ORDER BY id", (i,)))
  db.execute('DELETE FROM search WHERE rowid = ?', (i,))
  db.execute('INSERT INTO search(rowid, title, body, comments) VALUES(?, ?, ?, ?)', (i, title, body, text))


def edit(i, d, author, t, log = True):
  'Set the fields in d on issue i: one event per change unless not log.  In a transaction.'
  old, sets, evs = db.execute('SELECT * FROM issues WHERE id = ?', (i,)).fetchone(), {}, []
  for k in set(d) - FIELDS: raise Error('unknown field ' + k)

  def put(k, v, new, was):
    sets[k] = v
    evs.append(('edit', dict(field = k, old = was, new = new)))

  for k in [k for k in TEXT if k in d]:
    v = d[k] or None if k == 'key' else d[k]
    if not isinstance(v, str) and v is not None or k == 'title' and not v: raise Error(k + ': text')
    if k in VALID and v not in VALID[k]: raise Error(f'{k}: ' + ', '.join(VALID[k]))
    if v != old[k]: put(k, v, v, old[k])
  for k in [k for k in JSON if k in d]:
    v = d[k]
    if not isinstance(v, JSON[k]) and (v is not None or k == 'labels'): raise Error(f'{k}: {JSON[k].__name__}')
    if v != loads(old[k]): put(k, json.dumps(v), v, loads(old[k]))
  if 'labels' in d:
    if not all(isinstance(x, str) and LABEL.match(x) for x in d['labels']): raise Error('labels: names')
    define(old['repo'], dict.fromkeys(d['labels'], (COLOR, '')))
  if 'project' in d:
    p = project(d['project'], repo = old['repo'])
    if repo_of(p['id']) != old['repo']: raise Error('project: not in the repo of ' + ref_of(i))
    if p['id'] != old['project']:
      was = db.execute('SELECT key FROM projects WHERE id = ?', (old['project'],)).fetchone()[0]
      put('project', p['id'], p['key'], was)
  if 'parent' in d:
    p = d['parent'] and find(d['parent'], repo = old['repo'])
    if p and i in [r[0] for r in db.execute(UP, (p,))]: raise Error('parent: itself or a child')
    if p != old['parent']: put('parent', p, ref_of(p), ref_of(old['parent']))
  if 'state' in d or 'resolution' in d:
    state, res = d.get('state', old['state']), d.get('resolution', old['resolution'])
    if state not in STATES: raise Error('state: ' + ', '.join(STATES))
    if state == 'closed' and res not in RESOLUTIONS:
      raise Error('closed needs a resolution: ' + ', '.join(RESOLUTIONS))
    if state != 'closed':
      if d.get('resolution'): raise Error('resolution: only when closed')
      res = None
    if (state, res) != (old['state'], old['resolution']):
      sets.update(state = state, resolution = res)
      if state != old['state']: sets['closed'] = t if state == 'closed' else None
      evs.append(('state', dict(old = old['state'], new = state, resolution = res)))
  if 'depends' in d:
    new = [find(r, repo = old['repo']) for r in d['depends']]
    if i in new: raise Error('depends: itself')
    have = {r[0] for r in db.execute('SELECT depends_on FROM deps WHERE issue = ?', (i,))}
    for x in dict.fromkeys(new):
      if x not in have:
        db.execute('INSERT INTO deps VALUES(?, ?)', (i, x))
        evs.append(('depends', dict(add = ref_of(x))))
    for x in have - set(new):
      evs.append(('depends', dict(remove = ref_of(x))))
      db.execute('DELETE FROM deps WHERE issue = ? AND depends_on = ?', (i, x))
  if 'refs' in d:
    if not all(isinstance(r, str) and r for r in d['refs']): raise Error('refs: text')
    have = {r[0] for r in db.execute('SELECT ref FROM refs WHERE issue = ?', (i,))}
    for r in dict.fromkeys(d['refs']):
      if r not in have:
        db.execute('INSERT INTO refs VALUES(?, ?)', (i, r))
        evs.append(('ref', dict(add = r)))
    for r in have - set(d['refs']):
      db.execute('DELETE FROM refs WHERE issue = ? AND ref = ?', (i, r))
      evs.append(('ref', dict(remove = r)))
  if sets or evs:
    sets['updated'] = t
    db.execute(f'UPDATE issues SET {", ".join(k + " = ?" for k in sets)} WHERE id = ?', (*sets.values(), i))
  if log:
    for kind, data in evs: event(i, kind, data, author, t)
  return bool(sets or evs)


def insert(pid, d, author, t):
  'A new issue in project pid with the fields in d: its id.  In a transaction; index it after.'
  repo = repo_of(pid)
  n = db.execute('SELECT coalesce(max(n), 0) + 1 FROM issues WHERE repo = ?', (repo,)).fetchone()[0]
  i = db.execute("INSERT INTO issues(repo, n, project, title, body, priority, size, labels, "
    "state, author, created, updated) VALUES(?, ?, ?, ?, '', 'normal', '', '[]', 'open', ?, ?, ?)",
    (repo, n, pid, d['title'], author, t, t)).lastrowid
  event(i, 'created', {}, author, t)
  edit(i, d, author, t, False)
  return i


def kids_state(kids):
  '''(state, resolution) of an issue from its children's: closed when all
  are, completed if any is, else not planned; else open.'''
  if any(s != 'closed' for s, _ in kids): return 'open', None
  return 'closed', 'completed' if any(r == 'completed' for _, r in kids) else 'not planned'


def rollup(*ps, author, t):
  '''Set the state of issues ps and their ancestors from their children, as
  the change's author.  Their refs: their status is derived from their
  children's.  In a transaction.'''
  out = []
  for p in filter(None, ps):
    for x, in db.execute(UP, (p,)).fetchall():
      kids = db.execute('SELECT state, resolution FROM issues WHERE parent = ?', (x,)).fetchall()
      if kids: edit(x, dict(zip(('state', 'resolution'), kids_state(kids))), author, t)
      out.append(ref_of(x))
  return list(dict.fromkeys(out))


def create(d, author):
  'POST /_issues {issue}'
  if not d.get('title'): raise Error('title required')
  repo = site_repo(d['site']) if d.get('site') else d.get('repo')
  if not d.get('project') and not repo: raise Error('project, repo or site required')
  p = project(d.get('project') or repo, repo = repo)
  t = now()
  with tx():
    i = insert(p['id'], {k: v for k, v in d.items() if k not in ('project', 'repo', 'site')}, author, t)
    index(i)
    ups = rollup(parent_of(i), author = author, t = t)
  out = get(i)
  for ref in [out['ref']] + ups: changed(ref = ref)
  return out


def parent_of(i): return db.execute('SELECT parent FROM issues WHERE id = ?', (i,)).fetchone()[0]


def patch(i, d, author):
  t = now()
  with tx():
    was = parent_of(i)
    if edit(i, d, author, t): index(i)
    ups = rollup(was, parent_of(i), author = author, t = t)
  out = get(i)
  for ref in [out['ref']] + ups: changed(ref = ref)
  return out


def add(i, what, d, author, session = None):
  '''POST /_issues/<ref>/comments, /questions, /answers, /withdrawals,
  /sessions, /work, /review: the event.  session: the author's.'''
  if what == 'comments': kind, data = 'comment', dict(text = comment_text(d))
  elif what in WORK:
    if db.execute("SELECT 1 FROM issues WHERE id = ? AND state = 'closed'", (i,)).fetchone():
      raise Error(f'{ref_of(i)} is closed: the owner reopens it')
    kind, data = what, dict(session = session) if what == 'work' else {}
  elif what == 'sessions':
    if not isinstance(d['id'], str) or not d['id']: raise Error('id required')
    kind, data = 'session', dict(id = d['id'], title = str(d.get('title') or ''))
  elif what == 'questions':
    if not isinstance(d['questions'], list) or not d['questions']: raise Error('questions: a list')
    kind, data = 'question', dict(questions = d['questions'])
  else:
    q = db.execute("SELECT id FROM events WHERE id = ? AND issue = ? AND kind = 'question'",
      (d['question'], i)).fetchone()
    if not q: raise Error(f'no question {d["question"]} on {ref_of(i)}')
    if db.execute("SELECT 1 FROM events WHERE issue = ? AND kind IN ('answer', 'withdrawn') AND "
        "json_extract(data, '$.question') = ?", (i, q[0])).fetchone():
      raise Error(f'question {q[0]} is answered or withdrawn')
    if what == 'withdrawals': kind, data = 'withdrawn', dict(question = q[0])
    else:
      if not isinstance(d['answers'], dict): raise Error('answers: {question: answer}')
      kind, data = 'answer', dict(question = q[0], answers = d['answers'], notes = d.get('notes') or {})
  t, ups = now(), []
  with tx():
    e = event(i, kind, data, author, t)
    db.execute('UPDATE issues SET updated = ? WHERE id = ?', (t, i))
    if kind == 'comment': index(i)
    if kind == 'answer' and db.execute(f'SELECT 1 FROM issues WHERE id = ? AND {HAS}', (i, 'decision')).fetchone():
      edit(i, dict(state = 'closed', resolution = 'completed'), author, t)  # answering a decision settles it
      ups = rollup(parent_of(i), author = author, t = t)
    if kind in WORK or kind == 'comment' and author == 'owner':
      ups = rollup(parent_of(i), author = author, t = t)  # their status
  for ref in [ref_of(i)] + ups: changed(ref = ref)
  return dict(id = e, at = t, author = author, kind = kind, data = data)


def comment_text(d):
  if not isinstance(d['text'], str) or not d['text'].strip(): raise Error('text required')
  return d['text']


def edit_comment(i, e, d, author):
  '''PATCH /_issues/<ref>/comments/<event id> {text}: the comment, edited:
  "edited" the time, "edits" [{at, by, old}] oldest first.  The owner edits
  any comment, an agent its own.'''
  row = db.execute("SELECT * FROM events WHERE id = ? AND issue = ? AND kind = 'comment'", (e, i)).fetchone()
  if not row: raise Error(f'no comment {e} on {ref_of(i)}', 404)
  if author not in ('owner', row['author']): raise Error("only the owner edits another's comment", 403)
  data, new, t = json.loads(row['data']), comment_text(d), now()
  if new != data['text']:
    data = dict(data, text = new, edited = t, edits = data.get('edits', []) + [dict(at = t, by = author,
      old = data['text'])])
    with tx():
      db.execute('UPDATE events SET data = ? WHERE id = ?', (json.dumps(data), e))
      db.execute('UPDATE issues SET updated = ? WHERE id = ?', (t, i))
      index(i)
    changed(ref = ref_of(i))
  return dict(id = e, at = row['at'], author = row['author'], kind = 'comment', data = data)


def events(i):
  'Oldest first: by time, then as stored (imports add events with their old times)'
  return [dict(id = r['id'], at = r['at'], author = r['author'], kind = r['kind'], data = loads(r['data']))
    for r in db.execute('SELECT * FROM events WHERE issue = ? ORDER BY at, id', (i,))]


def shot(i, name, method, data, author = 'owner'):
  'PUT or GET /_issues/<ref>/shots/<name>.<png|jpg|gif|webp>: an image; a new one is an image event.'
  m = IMAGE.match(name)
  if not m: raise Error('name: letters, digits, _ and -, then .png, .jpg, .gif or .webp')
  f, ref = shot_file(i, name), ref_of(i)
  if method == 'GET':
    if not os.path.isfile(f): raise Error('no image ' + name, 404)
    with open(f, 'rb') as fd: return fd.read()
  if not data.startswith(MAGIC[m[1]]): raise Error(f'not a {m[1]} image')
  with open(f + '.tmp', 'wb') as fd: fd.write(data)
  os.replace(f + '.tmp', f)
  t = now()
  with tx():
    if db.execute('INSERT INTO shots VALUES(?, ?, ?) ON CONFLICT DO NOTHING', (i, name, t)).rowcount:
      event(i, 'image', dict(name = name), author, t)
    db.execute('UPDATE issues SET updated = ? WHERE id = ?', (t, i))
  changed(ref = ref)
  return dict(name = name, url = f'/_issues/{ref}/shots/{quote(name)}')


# Projects
def projects():
  'Every project, flat, parents first, with counts that include subprojects.'
  rows = db.execute(f"SELECT p.* FROM projects p {REPO.format('p')} ORDER BY p.key").fetchall()
  own, kids, keys, out = {}, {}, {r['id']: r['key'] for r in rows}, []
  for p, s, c in db.execute('SELECT project, state, count(*) FROM issues GROUP BY project, state'):
    own.setdefault(p, {})[s] = c
  for r in rows: kids.setdefault(r['parent'], []).append(r)

  def walk(r):
    counts = {s: own.get(r['id'], {}).get(s, 0) for s in STATES}
    p = dict(key = r['key'], repo = r['repo'], parent = keys.get(r['parent']), title = r['title'] or r['key'],
      body = r['body'],
      doc = r['doc'], state = r['state'], next = r['next'], chart = loads(r['chart']), counts = counts)
    if r['parent'] is None: p.update(prefix = r['prefix'], sites = loads(r['sites']))
    out.append(p)
    for k in kids.get(r['id'], []):
      for s, c in walk(k).items(): counts[s] += c
    return counts

  for r in kids.get(None, []): walk(r)
  return out


def set_project(pid, d, new = False):
  'Check and write the fields in d of project pid (new: its key and parent).'
  for k in set(d) - {'key', 'parent', 'title', 'body', 'doc', 'state', 'next', 'chart'}: raise Error('unknown field ' + k)
  row = None if new else db.execute('SELECT * FROM projects WHERE id = ?', (pid,)).fetchone()
  if row and row['parent'] is None and {'key', 'parent'} & set(d):
    raise Error("a repo: key and parent are the workspace's")
  if d.get('state') not in PROJECT_STATES: raise Error('state: paused, stopped, report, idea or null')
  if 'key' in d and (not isinstance(d['key'], str) or not d['key'] or set('@/') & set(d['key'])):
    raise Error('key: text without @ or /')
  if 'parent' in d:
    p = project(d['parent'], repo = repo_of(pid))
    if p['repo'] != repo_of(pid): raise Error('parent: not in the same repo')
    if p['id'] in [r[0] for r in db.execute(TREE, (pid,))]: raise Error('parent: inside the project')
    d = dict(d, parent = p['id'])
  if 'chart' in d: d = dict(d, chart = json.dumps(d['chart']))
  if d: db.execute(f'UPDATE projects SET {", ".join(k + " = ?" for k in d)} WHERE id = ?', (*d.values(), pid))


def new_project(d, repo = None):
  'Project d {key, parent, ...}, its parent found in repo: its id.  In a transaction.'
  if not d.get('key') or not d.get('parent'): raise Error('key and parent required')
  r = project(d['parent'], repo = repo)['repo']
  pid = db.execute('INSERT INTO projects(repo, key) VALUES(?, ?)', (r, d['key'])).lastrowid
  set_project(pid, d, True)
  return pid


def delete_project(p, author):
  "Project p gone, its issues and subprojects moved to its parent.  In a transaction."
  if p['parent'] is None: raise Error("a repo: it is the workspace's")
  up, t = db.execute('SELECT key FROM projects WHERE id = ?', (p['parent'],)).fetchone()[0], now()
  for i, in db.execute('SELECT id FROM issues WHERE project = ?', (p['id'],)).fetchall():
    try: edit(i, dict(project = p['repo'] + '/' + up), author, t)
    except sqlite3.IntegrityError: raise Error(f'{ref_of(i)}: its key is taken in {up}')
  db.execute('UPDATE projects SET parent = ? WHERE parent = ?', (p['parent'], p['id']))
  db.execute('DELETE FROM projects WHERE id = ?', (p['id'],))


def project_request(method, key, d, repo, author):
  '''POST /_issues/projects {project} (key None), PATCH /_issues/projects/<key>
  {fields}, DELETE it; repo: the request's, where key and parent are found.'''
  p = key and project(key, 404, repo)
  try:
    with tx():
      if method == 'DELETE': delete_project(p, author)
      elif key: set_project(p['id'], d)
      else: p = dict(id = new_project(d, repo))
  except sqlite3.IntegrityError: raise Error('project key taken: ' + d['key'])
  if method == 'DELETE':
    changed(project = p['key'], repo = p['repo'])
    return {}
  r = db.execute('SELECT repo, key FROM projects WHERE id = ?', (p['id'],)).fetchone()
  changed(project = r['key'], repo = r['repo'])
  return next(p for p in projects() if (p['repo'], p['key']) == tuple(r))


# Labels: per repo, made by their first use or set
def labels(repo = None):
  'GET /_issues/labels?repo=|site=: the labels of repo, else of every repo.'
  repo = repo and repo_key(repo)
  return dict(labels = [dict(r) for r in db.execute('SELECT * FROM labels WHERE ? IS NULL OR repo = ? '
    'ORDER BY repo, name', (repo, repo))])


def relabel(repo, name, new):
  "Rename label name on repo's issues to new; None removes it."
  for i, ls in db.execute(f'SELECT id, labels FROM issues WHERE repo = ? AND {HAS}', (repo, name)).fetchall():
    ls = [new if x == name else x for x in json.loads(ls)]
    db.execute('UPDATE issues SET labels = ? WHERE id = ?', (json.dumps(list(dict.fromkeys(filter(None, ls)))), i))


def label_request(method, repo, name, d):
  '''PUT /_issues/labels/<repo>/<name> {name, color, description}: make or
  change it, a new name renames it on the issues; DELETE: remove it from them.'''
  repo = repo_key(repo)
  row = db.execute('SELECT * FROM labels WHERE repo = ? AND name = ?', (repo, name)).fetchone()
  if method == 'DELETE' and not row: raise Error(f'no label {name}', 404)
  for k in set(d) - {'name', 'color', 'description'}: raise Error('unknown field ' + k)
  new = d.get('name', name) if method == 'PUT' else None
  if new is not None and not (isinstance(new, str) and LABEL.match(new)): raise Error('name: no /, @ or ,')
  if not HEX.match(d.get('color', COLOR)): raise Error('color: #rrggbb')
  try:
    with tx():
      db.execute('DELETE FROM labels WHERE repo = ? AND name = ?', (repo, name))
      if new: db.execute('INSERT INTO labels VALUES(?, ?, ?, ?)', (repo, new,
        d.get('color', row and row['color'] or COLOR), str(d.get('description', row and row['description'] or ''))))
      if row and new != name: relabel(repo, name, new)
  except sqlite3.IntegrityError: raise Error('label taken: ' + new)
  changed(project = repo, repo = repo)
  return labels(repo)

# progress.json: imported once, then built from the store
STATE_IN = dict(todo = ('open', None), doing = ('open', None), done = ('closed', 'completed'),
  dropped = ('closed', 'not planned'))  # doing: a work event too
CHART = ('lane', 'col', 'label', 'span', 'opt')


def header(q):
  "AskUserQuestion's header, at most 12 characters: q's first words."
  w = q.split()
  h = w[0][:12]
  for x in w[1:]:
    if len(h + x) >= 12: break
    h += ' ' + x
  return h.rstrip(',.;:?')


def imported(pid, d, state, date, author, t, note = None, ask = None, answer = None):
  '''An imported issue in project pid, its events at its date (a day), else t:
  note the first comment, the question ask and its answer, a state event only
  with a date, a work event when doing.  Its id.  In a transaction.'''
  at = date + 'T00:00:00Z' if date else t
  s, res = STATE_IN[state]
  i = insert(pid, dict(d, state = s, resolution = res), author, at)
  if state == 'doing': event(i, 'work', dict(session = None), author, at)
  if note: event(i, 'comment', dict(text = note), author, at)
  if ask:
    q = event(i, 'question', dict(questions = [ask]), author, at)
    if answer: event(i, 'answer', dict(answer, question = q), author, at)
  if date and s != 'open': event(i, 'state', dict(old = 'open', new = s, resolution = res), author, at)
  index(i)
  return i


def import_progress(data, author):
  '''POST /_issues/import {progress.json}: its projects (under their repo,
  else the repo of their doc), items, parts, edges and decisions, in one
  transaction.'''
  repo_of_p = lambda p: p.get('repo') or p['doc'].split('/')[1]
  for p in data['projects']:
    if db.execute('SELECT 1 FROM projects WHERE repo = ? AND key = ?', (repo_of_p(p), p['id'])).fetchone():
      raise Error('imported already: ' + p['id'])
  t, keys, docs = now(), {}, {}  # keys: (project id, item id): issue id; docs: doc path: project ids
  count = lambda: db.execute('SELECT count(*) FROM issues').fetchone()[0]
  with tx():
    before = count()
    for p in data['projects']:
      repo = repo_of_p(p)
      if not db.execute('SELECT 1 FROM projects WHERE key = ? AND parent IS NULL', (repo,)).fetchone():
        raise Error(f"{p['id']}: {repo} is not a repo in the workspace")
      pid = new_project(dict({k: p[k] for k in ('title', 'doc', 'state', 'next') if k in p}, key = p['id'],
        parent = repo, chart = {k: p[k] for k in ('groups', 'lanes', 'columns') if k in p} or None), repo)
      docs.setdefault(p['doc'].partition('#')[0], []).append(pid)
      for x in p['items']:
        parts = x.get('parts', {})
        done = all(s == 'done' for _, s in parts.values())  # with parts: its status is theirs
        i = keys[pid, x['id']] = imported(pid, dict(title = x['title'], key = x['id'],
          chart = {k: x[k] for k in CHART if k in x} or None),
          ('done' if done else 'todo') if parts else x.get('state', 'todo'), x.get('date'), author, t, x.get('note'))
        for k, (name, s) in parts.items():
          imported(pid, dict(title = name, key = f'{x["id"]}/{k}', parent = ref_of(i), chart = dict(lane = k)),
            s, None, author, t)
      for a, b in p.get('edges', []): db.execute('INSERT INTO deps VALUES(?, ?)', (keys[pid, b], keys[pid, a]))
    for doc, ds in data.get('decisions', {}).items():
      repo = doc.split('/')[1]
      pids = docs.get(doc.partition('#')[0]) or [project(repo, repo = repo)['id']]
      for x in ds:
        q = x['q']
        ask = dict(question = q, header = header(q), options = [dict(label = o) for o in x.get('options', [])],
          multiSelect = False, **{k: x[k] for k in ('recommend',) if k in x})
        answer = dict(answers = {q: x['choice']}, notes = {q: x['rejected']} if 'rejected' in x else {}) \
          if 'choice' in x else None
        i = imported(pids[0], dict(title = q, key = x['id'], labels = ['decision'], body = x.get('text', ''),
          refs = [doc], chart = dict(layers = x['layers']) if 'layers' in x else None),
          'done' if x['state'] == 'settled' else 'todo', x.get('date'), author, t, ask = ask, answer = answer)
        if 'when' in x:
          row = db.execute(f'SELECT id FROM issues WHERE key = ? AND parent IS NULL AND NOT {HAS} AND '
            f'project IN ({",".join("?" * len(pids))}) ORDER BY id', (x['when'], 'decision', *pids)).fetchone()
          if not row: raise Error(f'{doc} {x["id"]}: no item {x["when"]}')
          db.execute('INSERT INTO deps VALUES(?, ?)', (row[0], i))
    n = count() - before
  for p in data['projects']: changed(project = p['id'], repo = repo_of_p(p))
  return dict(projects = len(data['projects']), issues = n)


# The old notes and ui-gaps.md: imported once
NOTE_STATES = dict(open = ('open', None), fixed = ('open', None), closed = ('closed', 'completed'))  # fixed: in review
PICKS = {'': ('open', None), 'build': ('open', None), 'later': ('open', None), 'drop': ('closed', 'not planned')}
HEADING = re.compile(r'(#{2,4}) (.*) \{#([\w-]+)\}$')
GAP_KEY = re.compile(r'- (size|recommend|suggested|pick|doc):(.*)$')


def import_notes(data):
  '''POST /_issues/import/notes {notes: {site: [note]}, shots: {id: base64 PNG}}:
  each note the owner's issue in its site's repo, its reply an agent's
  comment, its PNG a screenshot, in one transaction.'''
  shots = {k: base64.b64decode(v) for k, v in data.get('shots', {}).items()}
  for k, v in shots.items():
    if not v.startswith(b'\x89PNG\r\n\x1a\n'): raise Error(k + ': not a PNG')
  n = 0
  with tx():
    for site, notes in data['notes'].items():
      repo = site_repo(site)
      for x in notes:
        title, _, body = x['text'].strip().partition('\n')
        if db.execute('SELECT 1 FROM issues WHERE repo = ? AND title = ? AND created = ?',
            (repo, title, x['created'])).fetchone(): raise Error(f'imported already: {site} {x["id"]}')
        s, res = NOTE_STATES[x['status']]
        i = insert(project(repo, repo = repo)['id'], dict(title = title, body = body.strip(),
          labels = [x['type']], priority = x['priority'], state = s, resolution = res,
          anchor = dict(x.get('anchor') or {}, page = x['page'])), 'owner', x['created'])
        if x['id'] in shots:
          name = x['id'] + '.png'
          with open(shot_file(i, name), 'wb') as f: f.write(shots[x['id']])
          db.execute('INSERT INTO shots VALUES(?, ?, ?)', (i, name, x['created']))
          event(i, 'image', dict(name = name), 'owner', x['created'])
        if x['status'] == 'fixed': event(i, 'review', {}, 'agent', x['updated'])
        if s != 'open': event(i, 'state', dict(old = 'open', new = s, resolution = res), 'owner', x['updated'])
        if x.get('reply'): event(i, 'comment', dict(text = x['reply']), 'agent', x['updated'])
        db.execute('UPDATE issues SET updated = ? WHERE id = ?', (x['updated'], i))
        index(i)
        n += 1
  for repo in {site_repo(s) for s in data['notes']}: changed(project = repo, repo = repo)
  return dict(issues = n)


def gaps(text):
  "A ui-gaps.md's headings in order: dict(level, title, id, keys, text, feedback)."
  out = []
  for l in text.splitlines():
    m, k, h = HEADING.match(l), GAP_KEY.match(l), out and out[-1]
    if m: out.append(dict(level = len(m[1]), title = m[2], id = m[3], keys = {}, text = [], feedback = None))
    elif not h: continue
    elif h['feedback'] is not None: h['feedback'].append(l)
    elif l == 'Feedback:': h['feedback'] = []
    elif k and not any(h['text']): h['keys'][k[1]] = k[2].strip()
    else: h['text'].append(l)
  for h in out: h.update(text = '\n'.join(h['text']).strip(), feedback = '\n'.join(h['feedback'] or []).strip())
  return out


def import_gaps(data):
  '''POST /_issues/import/gaps {repo, text}: a ui-gaps.md, in one transaction.
  An area (##) with items, text or feedback becomes project gaps-<id> under
  the repo, its text the project's body, its feedback the owner's comment on
  an issue "<area> feedback".  An item (###; #### a child of its ###) becomes
  an issue keyed by its id, labelled decision without a pick line, closed
  completed when answered, else feature (task in Research); pick build, later
  (labelled later too) or empty is open, drop closed not planned;
  recommend and suggested the agent's first comment, feedback the owner's.'''
  repo, t, new, n = project(data['repo'], repo = data['repo']), now(), [], 0
  if repo['parent'] is not None: raise Error(data['repo'] + ': not a repo')
  with tx():
    for h in gaps(data['text']):
      k, pick = h['keys'], h['keys'].get('pick')
      if h['level'] == 2:
        area, pid, item = h, None, None
        if not h['feedback'] and not h['text']: continue
      if not pid:
        key = 'gaps-' + area['id']
        if db.execute('SELECT 1 FROM projects WHERE repo = ? AND key = ?', (repo['key'], key)).fetchone():
          raise Error('imported already: ' + key)
        pid = new_project(dict(key = key, title = area['title'], body = area['text'], parent = repo['key'],
          doc = area['keys'].get('doc')), repo['key'])
        new.append(key)
      if h['level'] == 2:
        if not h['feedback']: continue
        d = dict(title = h['title'] + ' feedback')
      else:
        if pick not in (None, *PICKS): raise Error(f'{h["id"]}: pick {pick}')
        s, res = ('closed', 'completed') if pick is None and h['feedback'] else PICKS[pick or '']
        d = dict(title = h['title'], body = h['text'], key = h['id'], size = k.get('size', ''),
          labels = ['decision' if pick is None else 'task' if area['id'] == 'research' else 'feature'] +
          ['later'] * (pick == 'later'), state = s, resolution = res,
          parent = ref_of(item) if h['level'] == 4 else None)
      i = insert(pid, d, 'agent', t)
      note = '; '.join(f'{x}: {k[x]}' for x in ('recommend', 'suggested') if k.get(x))
      if note: event(i, 'comment', dict(text = note), 'agent', t)
      if h['feedback']: event(i, 'comment', dict(text = h['feedback']), 'owner', t)
      index(i)
      if h['level'] == 3: item = i
      if h['level'] == 4: rollup(item, author = 'agent', t = t)
      n += 1
  for key in new: changed(project = key, repo = repo['key'])
  return dict(projects = len(new), issues = n)


# A repo's issues as one file: exported, imported as they were, or deleted
FORMAT, FORMAT_VERSION = 'jmpdsk-issues', 1
COLUMNS = ('n', 'key', 'title', 'body', 'priority', 'size', 'state', 'resolution', 'author', 'created', 'updated',
  'closed')
PROJECT_FIELDS = ('title', 'body', 'doc', 'state', 'next')
IN_REPO = 'IN (SELECT id FROM issues WHERE repo = ?)'


def dump(v): return None if v is None else json.dumps(v)


def listed(r):
  'The row of repo r (its key or prefix), listed in the workspace.'
  row = db.execute('SELECT * FROM projects WHERE parent IS NULL AND prefix IS NOT NULL AND ? IN (key, prefix)',
    (r,)).fetchone()
  if not row: raise Error(f'no repo {r} in the workspace', 404)
  return row


def export(r):
  '''GET /_issues/export?repo=: repo r's projects, labels and issues with
  their threads and screenshots (base64).'''
  r = listed(r)
  repo, keys = r['key'], dict(db.execute('SELECT id, key FROM projects WHERE repo = ?', (r['key'],)).fetchall())

  def image(i, name):
    try:
      with open(shot_file(i, name), 'rb') as f: return base64.b64encode(f.read()).decode()
    except FileNotFoundError: return None

  def issue(x):
    i = x['id']
    return dict({k: x[k] for k in COLUMNS}, project = keys[x['project']], labels = loads(x['labels']),
      anchor = loads(x['anchor']), chart = loads(x['chart']),
      parent = (refs_of('SELECT parent FROM issues WHERE id = ?', i) or [None])[0],
      depends = refs_of('SELECT depends_on FROM deps WHERE issue = ?', i),
      refs = [y[0] for y in db.execute('SELECT ref FROM refs WHERE issue = ? ORDER BY rowid', (i,))],
      events = events(i), shots = [dict(name = n, created = c, data = image(i, n)) for n, c in
        db.execute('SELECT name, created FROM shots WHERE issue = ? ORDER BY created, name', (i,)).fetchall()])

  return dict(format = FORMAT, version = FORMAT_VERSION, repo = repo, prefix = r['prefix'], exported = now(),
    projects = [dict({k: p[k] for k in PROJECT_FIELDS}, key = p['key'], parent = keys.get(p['parent']),
      chart = loads(p['chart'])) for p in db.execute('SELECT * FROM projects WHERE repo = ? ORDER BY id', (repo,))],
    labels = [dict(name = n, color = c, description = d) for n, c, d in
      db.execute('SELECT name, color, description FROM labels WHERE repo = ? ORDER BY name', (repo,))],
    issues = [issue(x) for x in db.execute('SELECT * FROM issues WHERE repo = ? ORDER BY n', (repo,)).fetchall()])


def import_repo(d, into = None):
  '''POST /_issues/import {an export}: its issues as they were (numbers,
  threads, authors, times), into its repo, which has the same prefix and no
  issues, in one transaction.  Links to issues not in it are dropped.
  into: the repo it must be.'''
  if d.get('format') != FORMAT: raise Error('not a file of jmpdsk issue export')
  if d['version'] != FORMAT_VERSION: raise Error(f'version {d["version"]}: this jmpdsk reads {FORMAT_VERSION}')
  r, pre = listed(d['repo']), d['prefix']
  repo = r['key']
  if repo != d['repo'] or into and repo_key(into) != repo: raise Error(f'the file has the issues of {d["repo"]}')
  if r['prefix'] != pre: raise Error(f'{repo} has the prefix {r["prefix"]}, the file {pre}: change it to {pre} first')
  if db.execute('SELECT 1 FROM issues WHERE repo = ?', (repo,)).fetchone():
    raise Error(f'{repo} has issues: import into a repo with none')
  ns = {x['n'] for x in d['issues']}
  ours = lambda ref: (m := REF.match(ref)) and m[1] == pre and int(m[2]) in ns and int(m[2])
  ids, pids, qs, files, dropped = {}, {}, {}, [], []  # ids: n: issue id; qs: question event id: new one
  try:
    with tx():
      for p in d['projects']:
        pids[p['key']] = db.execute(f'''INSERT INTO projects(repo, key, chart, {", ".join(PROJECT_FIELDS)})
          VALUES(?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(repo, key) DO UPDATE SET chart = excluded.chart,
          {", ".join(f"{k} = excluded.{k}" for k in PROJECT_FIELDS)} RETURNING id''',
          (repo, p['key'], dump(p['chart']), *[p[k] for k in PROJECT_FIELDS])).fetchone()[0]
      for p in d['projects']:
        if p['parent']: db.execute('UPDATE projects SET parent = ? WHERE id = ?', (pids[p['parent']], pids[p['key']]))
      db.execute('DELETE FROM labels WHERE repo = ?', (repo,))
      db.executemany('INSERT INTO labels VALUES(?, ?, ?, ?)', [(repo, x['name'], x['color'], x['description'])
        for x in d['labels']])
      for x in d['issues']:
        ids[x['n']] = db.execute(f'INSERT INTO issues(repo, project, labels, anchor, chart, {", ".join(COLUMNS)}) '
          f'VALUES({", ".join("?" * (5 + len(COLUMNS)))})', (repo, pids[x['project']], json.dumps(x['labels']),
          dump(x['anchor']), dump(x['chart']), *[x[k] for k in COLUMNS])).lastrowid
      for x in d['issues']:
        i, ref = ids[x['n']], f'{pre}-{x["n"]}'
        kept = lambda what, y: ours(y) or dropped.append(f'{ref} {what} {y}')
        if x['parent'] and kept('parent', x['parent']):
          db.execute('UPDATE issues SET parent = ? WHERE id = ?', (ids[ours(x['parent'])], i))
        for y in x['depends']:
          if kept('depends on', y): db.execute('INSERT INTO deps VALUES(?, ?)', (i, ids[ours(y)]))
        for y in x['refs']:
          if not REF.match(y) or kept('refs', y): db.execute('INSERT INTO refs VALUES(?, ?)', (i, y))
        for e in x['events']:
          data = dict(e['data'], question = qs[e['data']['question']]) if e['kind'] in ('answer', 'withdrawn') \
            else e['data']
          new = event(i, e['kind'], data, e['author'], e['at'])
          if e['kind'] == 'question': qs[e['id']] = new
        for s in x['shots']:
          if not IMAGE.match(s['name']): raise Error(f'{ref}: image name {s["name"]}')
          db.execute('INSERT INTO shots VALUES(?, ?, ?)', (i, s['name'], s['created']))
          if s['data']:
            files.append(shot_file(i, s['name']))
            with open(files[-1], 'wb') as f: f.write(base64.b64decode(s['data']))
        index(i)
  except BaseException:
    for f in files: os.remove(f)
    raise
  changed(project = repo, repo = repo)
  return dict(repo = repo, issues = len(ids), events = sum(len(x['events']) for x in d['issues']), dropped = dropped)


def delete_repo(r):
  '''DELETE /_issues/repos/<repo>: its issues with their events, links and
  screenshots, its projects and labels, gone for good; then the repo out of
  the workspace file.'''
  repo = repo_key(r)
  n = db.execute('SELECT count(*) FROM issues WHERE repo = ?', (repo,)).fetchone()[0]
  files = [shot_file(i, name) for i, name in db.execute(f'SELECT issue, name FROM shots WHERE issue {IN_REPO}', (repo,))]
  with tx():
    db.execute(f'UPDATE issues SET parent = NULL WHERE parent {IN_REPO} AND repo != ?', (repo, repo))
    for t, c in ('events', 'issue'), ('refs', 'issue'), ('shots', 'issue'), ('deps', 'issue'), \
        ('deps', 'depends_on'), ('search', 'rowid'):
      db.execute(f'DELETE FROM {t} WHERE {c} {IN_REPO}', (repo,))
    for t in 'issues', 'projects', 'labels': db.execute(f'DELETE FROM {t} WHERE repo = ?', (repo,))
  for f in files:
    with suppress(FileNotFoundError): os.remove(f)
  workspace.remove_repo(dict(name = repo))  # 404 when removed already
  changed(project = repo, repo = repo)
  return dict(repo = repo, issues = n)


def progress():
  '/_/progress.json built from the store, in the shape of the file it replaces.'
  with lock:
    connect()
    rows = db.execute(f'''SELECT i.*, r.prefix || '-' || i.n AS ref, {LAST},
      (SELECT at FROM (SELECT id, at, kind, lag(kind) OVER (ORDER BY at, id) AS prev FROM events WHERE issue = i.id
        AND (kind IN ('state', 'work', 'review') OR kind = 'comment' AND author = 'owner'))
        WHERE kind != 'comment' OR prev = 'review' ORDER BY id DESC LIMIT 1) AS since,  -- a comment: sent back
      (SELECT json_extract(data, '$.text') FROM events WHERE issue = i.id AND kind = 'comment'
        ORDER BY id LIMIT 1) AS note
      FROM issues i {REPO.format('i')} ORDER BY i.id''').fetchall()
    deps = db.execute('SELECT issue, depends_on FROM deps ORDER BY rowid').fetchall()
    # A decision's doc: its first doc ref
    docs = dict(db.execute("SELECT issue, ref FROM refs WHERE ref LIKE '/%' ORDER BY rowid DESC"))
    asks = {}  # decision: [its last question's id, the question, the answer to it]
    for e, i, kind, d in db.execute("SELECT e.id, e.issue, e.kind, e.data FROM events e JOIN issues i ON "
        f"i.id = e.issue WHERE {HAS} AND e.kind IN ('question', 'answer', 'withdrawn') ORDER BY e.id", ('decision',)):
      d = json.loads(d)
      if kind == 'question': asks[i] = [e, d['questions'][0], None]
      elif asks.get(i, [0])[0] != d['question']: pass
      elif kind == 'answer': asks[i][2] = d
      else: del asks[i]
    projects = db.execute(f"SELECT p.* FROM projects p {REPO.format('p')} WHERE p.parent IS NOT NULL "
      'ORDER BY p.id').fetchall()
    st = {r['id']: status(r) for r in rows}

  byid, kids, items, edges, whens, out = {r['id']: r for r in rows}, {}, {}, {}, {}, {}
  decision = lambda r: 'decision' in loads(r['labels'])
  is_item = lambda r: r['key'] and not r['parent'] and not decision(r)
  state = lambda r: 'done' if st[r['id']] == 'review' else st[r['id']]  # review: done, unconfirmed
  for r in rows:
    if r['parent']: kids.setdefault(r['parent'], []).append(r)
    elif is_item(r): items.setdefault(r['project'], []).append(r)
  for i, on in deps:
    if {i, on} - byid.keys(): continue  # in a removed repo
    a, b = byid[on], byid[i]
    if is_item(a) and is_item(b) and a['project'] == b['project']:
      edges.setdefault(a['project'], []).append([a['key'], b['key']])
    if decision(a) and is_item(b): whens.setdefault(on, b['key'])

  def common(r, d, note = True):
    'd with the date r reached its status, its note and its chart fields.'
    if r['since'] and st[r['id']] != 'todo': d['date'] = r['since'][:10]
    if note and r['note']: d['note'] = r['note']
    return dict(d, **loads(r['chart']) or {})

  def item(r):
    d = dict(id = r['key'], title = r['title'])
    if r['id'] in kids:
      d['parts'] = {(loads(k['chart']) or {}).get('lane') or k['key'] or str(k['n']): [k['title'], state(k)]
        for k in kids[r['id']]}
    else:
      d['state'] = state(r)
      if st[r['id']] == 'review': d['unconfirmed'] = True
    return common(r, d)

  for r in rows:
    if not decision(r) or r['id'] not in docs or r['resolution'] in ('not planned', 'duplicate'): continue
    d = dict(id = r['key'] or r['ref'], q = r['title'], state = 'settled' if r['state'] == 'closed' else 'open')
    if r['body']: d['text'] = r['body']
    _, q, a = asks.get(r['id'], [None, {}, None])
    if q.get('options'): d['options'] = [o['label'] for o in q['options']]
    if q.get('recommend'): d['recommend'] = q['recommend']
    if a:
      d['choice'] = next(iter(a['answers'].values()), '')
      if a['notes']: d['rejected'] = next(iter(a['notes'].values()))
    if r['id'] in whens: d['when'] = whens[r['id']]
    out.setdefault(docs[r['id']], []).append(common(r, d, False))

  return dict(projects = [dict(id = p['key'], repo = p['repo'], title = p['title'] or p['key'],
    **{k: p[k] for k in ('doc', 'next', 'state') if p[k]}, **loads(p['chart']) or {},
    items = [item(r) for r in items.get(p['id'], [])], **{'edges': edges[p['id']]} if p['id'] in edges else {})
    for p in projects], decisions = out)


def request(method, path, q, data, session):
  '''An /_issues request (path unquoted): (code, JSON body or PNG bytes).
  session: the X-Jmpdsk-Session header, the author's session.'''
  if session:
    with cond: author = agents.title(session) or session
  else: author = 'owner'
  parts, body = [p for p in path.split('/')[2:] if p], lambda: json.loads(data or '{}')
  at = next((k for k, p in enumerate(parts) if '@' in p), -1) + 1  # key@[R/]project: keys have slashes too
  if at:
    at += at < len(parts) and parts[at] not in (*ADDS, 'shots')
    parts[:at] = ['/'.join(parts[:at])]
  n, m, repo = len(parts), method, q.get('repo', [None])[0]  # repo: where bare project keys are found
  try:
    with lock:
      connect()
      if parts[:1] == ['projects']:
        if n == 1 and m == 'GET': return 200, dict(projects = projects())
        if n == 1 and m == 'POST': return 200, project_request(m, None, body()['project'], repo, author)
        if n > 1 and m in ('PATCH', 'DELETE'):
          return 200, project_request(m, '/'.join(parts[1:]), body() if m == 'PATCH' else {}, repo, author)
      elif parts[:1] == ['labels']:
        if n == 1 and m == 'GET': return 200, labels(site_repo(q['site'][0]) if 'site' in q else repo)
        if n == 3 and m in ('PUT', 'DELETE'):
          return 200, label_request(m, parts[1], parts[2], body() if m == 'PUT' else {})
      elif parts == ['export'] and m == 'GET': return 200, export(q['repo'][0])
      elif parts == ['import'] and m == 'POST':
        d = body()
        return 200, import_repo(d, repo) if d.get('format') == FORMAT or repo else import_progress(d, author)
      elif parts[:1] == ['repos'] and n == 2 and m == 'DELETE': return 200, delete_repo(parts[1])
      elif parts == ['import', 'notes'] and m == 'POST': return 200, import_notes(body())
      elif parts == ['import', 'gaps'] and m == 'POST': return 200, import_gaps(body())
      elif parts == ['progress'] and m == 'GET': return 200, progress()
      elif not n:
        if m == 'GET': return 200, listing(q)
        if m == 'POST': return 200, create(body()['issue'], author)
      else:
        i = find(parts[0], 404, repo)
        if n == 1 and m == 'GET': return 200, dict(get(i), events = events(i))
        if n == 1 and m == 'PATCH': return 200, patch(i, body(), author)
        if n == 2 and m == 'POST' and parts[1] in ADDS: return 200, add(i, parts[1], body(), author, session)
        if n == 3 and parts[1] == 'comments' and m == 'PATCH':
          return 200, edit_comment(i, int(parts[2]), body(), author)
        if n == 3 and parts[1] == 'shots' and m in ('GET', 'PUT'): return 200, shot(i, parts[2], m, data, author)
      raise Error(f'no {m} {path}', 404)
  except Error as e: return e.code, dict(error = str(e))
  except (ValueError, KeyError, TypeError, AttributeError) as e: return 400, dict(error = f'bad request: {e!r}')


# The CLI
def state_text(i):
  'open, open/doing, open/review or closed/<resolution>'
  return i['state'] + '/' + (i['resolution'] or i['status']) if i['status'] != 'todo' else 'open'


def line(i):
  key = ' ' + i['key'] if i['key'] else ''
  labels = ' ' + ','.join(i['labels']) if i['labels'] else ''
  return f'{i["ref"]}{key} {state_text(i)} {i["priority"]}{labels}: {i["title"]}' + ' (blocked)' * i['blocked']


def thread(e):
  'Markdown lines of an event.'
  d, kind, out = e['data'], e['kind'], []
  if kind == 'comment': out.append(d['text'])
  elif kind == 'edit': out.append(f'{d["field"]}: {json.dumps(d["old"])} → {json.dumps(d["new"])}')
  elif kind == 'state':
    out.append(f'{d["old"]} → {d["new"]}' + (f' ({d["resolution"]})' if d['resolution'] else ''))
  elif kind in ('depends', 'ref'): out += [f'{k} {v}' for k, v in d.items()]
  elif kind == 'question':
    out += [f'- {q.get("question")}' + (f' [{", ".join(o.get("label", "") for o in q.get("options", []))}]'
      if q.get('options') else '') for q in d['questions']]
  elif kind == 'answer':
    out += [f'To question {d["question"]}:'] + [f'- {k}: {v}' for k, v in d['answers'].items()] + \
      [f'- notes on {k}: {v}' for k, v in d['notes'].items()]
  elif kind == 'withdrawn': out.append(f'Withdrew question {d["question"]}')
  elif kind == 'session': out.append(f'{d["title"]} ({d["id"]})')
  elif kind == 'work': out.append('Working on it' + (f' (session {d["session"]})' if d['session'] else ''))
  elif kind == 'review': out.append('Ready for review')
  head = f'### {e["at"]} {e["author"]}: {kind}' + (f' {e["id"]}' if kind in ('question', 'comment') else '') + \
    (f' (edited {d["edited"]})' if d.get('edited') else '')
  return [head] + ([''] + out if out else [])


def markdown(i):
  'An issue with its thread, for an agent.'
  out = [f'# {i["ref"]}: {i["title"]}', '',
    f'- project: {i["project"]}' + (f', key: {i["key"]}' if i['key'] else ''),
    f'- {i["priority"]}' + (f', size {i["size"]}' if i['size'] else ''),
    f'- state: {state_text(i)}' + ', blocked' * i['blocked']]
  if i['labels']: out.append('- labels: ' + ', '.join(i['labels']))
  for k in ('parent', 'children', 'depends', 'refs'):
    v = i[k]
    if v: out.append(f'- {k}: ' + (v if isinstance(v, str) else ', '.join(v)))
  a = i['anchor'] or {}
  if a.get('page'): out.append(f'- page: {a["page"].get("url", "")} ({a["page"].get("title", "")})')
  out += [f'- {k}: ' + (v if isinstance(v, str) else json.dumps(v))
    for k, v in a.items() if k != 'page' and v not in (None, '', [])]
  out += ['- screenshot: ' + s['path'] for s in i['shots']]
  out.append(f'- by {i["author"]}, {i["created"]}; updated {i["updated"]}')
  if i.get('edited'): out.append(f'- description edited by {i["editor"]}, {i["edited"]}')
  if i['body']: out += ['', i['body']]
  out += ['', '## Thread', '']
  for e in i['events']:  # old state events to doing or done: their work or review event says it
    if e['kind'] != 'state' or e['data']['new'] not in ('doing', 'done'): out += thread(e) + ['']
  return '\n'.join(out).rstrip()


def cli(args):
  p = argparse.ArgumentParser(prog = 'jmpdsk issue', description = "The workspace's issues.  Talks "
    'to the running server at $JMPDSK_URL, else the last one started (~/.config/jmpdsk/url); '
    '$CLAUDE_CODE_SESSION_ID names the author.  An issue is CO-12 or key@project (P0.1@ai); a '
    'project is its key, or R/key in repo R (CO/cam) where the key is in more than one repo.')
  sub = p.add_subparsers(dest = 'cmd', required = True)
  ls = sub.add_parser('list', help = 'open issues, one line each')
  ls.add_argument('project', nargs = '?', help = 'with its subprojects; default: every one')
  ls.add_argument('--all', action = 'store_true', help = 'closed ones too')
  ls.add_argument('--label', action = 'append', default = [], help = 'repeatable: all of them')
  sub.add_parser('search', help = 'full text, every state').add_argument('query', help = 'FTS5 query')
  sub.add_parser('show', help = 'fields, refs, screenshots and thread, as markdown').add_argument('ref')
  nw = sub.add_parser('new', help = 'a new issue; prints its ref')
  nw.add_argument('title')
  nw.add_argument('--project', required = True)
  nw.add_argument('--label', action = 'append', default = [], help = 'repeatable')
  nw.add_argument('--priority', choices = VALID['priority'])
  nw.add_argument('--key')
  nw.add_argument('--depends', action = 'append', default = [], help = 'an issue; repeatable')
  nw.add_argument('--ref', action = 'append', default = [], help = 'a doc path, artifact:<id>, '
    'repo@sha or issue; repeatable')
  nw.add_argument('--body', help = '-: from stdin')
  cm = sub.add_parser('comment', help = 'add a comment')
  cm.add_argument('ref')
  cm.add_argument('text', help = '-: from stdin')
  cm.add_argument('--edit', type = int, metavar = 'ID', help = "replace comment ID's text (show lists the ids)")
  pj = sub.add_parser('project', help = 'projects: list, new, set, delete').add_subparsers(dest = 'pcmd',
    required = True)
  pj.add_parser('list', help = 'the tree with open counts').add_argument('repo', nargs = '?')
  pj.add_parser('delete', help = 'its issues and subprojects go to its parent').add_argument('key')
  for name in ('new', 'set'):
    pp = pj.add_parser(name, help = 'a new project under --parent' if name == 'new' else "change a project's fields")
    pp.add_argument('key')
    if name == 'new': pp.add_argument('--parent', required = True, help = 'a repo or project key')
    else:
      pp.add_argument('--parent')
      pp.add_argument('--rename', help = 'a new key')
    for k in ('title', 'doc', 'next'): pp.add_argument('--' + k)
    pp.add_argument('--body', help = 'the description; -: from stdin')
    pp.add_argument('--state', choices = [s for s in PROJECT_STATES if s] + ['none'])
  lb = sub.add_parser('label', help = "a repo's labels: list, set, delete").add_subparsers(dest = 'lcmd',
    required = True)
  lb.add_parser('list', help = "a repo's labels, else every repo's").add_argument('repo', nargs = '?')
  for name in ('set', 'delete'):
    lp = lb.add_parser(name, help = 'make or change a label' if name == 'set' else 'remove it from the issues too')
    lp.add_argument('name')
    lp.add_argument('--repo', required = True, help = 'its key or prefix')
    if name == 'set':
      lp.add_argument('--color', help = '#rrggbb')
      lp.add_argument('--description')
      lp.add_argument('--rename', help = 'a new name, on the issues too')
  sub.add_parser('work', help = "working on it: your session's").add_argument('ref')
  sub.add_parser('review', help = 'ready for the owner to review').add_argument('ref')
  st = sub.add_parser('set', help = 'change fields; --label, --depends and --ref add')
  st.add_argument('ref')
  st.add_argument('--priority', choices = VALID['priority'])
  st.add_argument('--title')
  st.add_argument('--body', help = 'the description; -: from stdin')
  st.add_argument('--label', action = 'append', default = [])
  st.add_argument('--depends', action = 'append', default = [])
  st.add_argument('--ref', dest = 'refs', action = 'append', default = [])
  ak = sub.add_parser('ask', help = 'ask the owner; prints the question id, with --wait the answers')
  ak.add_argument('ref')
  ak.add_argument('questions', help = "AskUserQuestion's input: '{\"questions\": [...]}'; -: from stdin")
  ak.add_argument('--wait', action = 'store_true', help = 'until the owner answers')
  sub.add_parser('export', help = "a repo's projects, labels and issues with their threads and screenshots: "
    'JSON on stdout').add_argument('repo', help = 'its key or prefix')
  sub.add_parser('import', help = "a file of export, into its repo, which has no issues; else a progress.json's "
    'projects, items and decisions, once').add_argument('file')
  sub.add_parser('import-notes', help = 'the old notes and their screenshots, once').add_argument('path',
    help = 'a notes folder or its <site>.json')
  ig = sub.add_parser('import-gaps', help = "a ui-gaps.md's areas and items, once")
  ig.add_argument('file')
  ig.add_argument('--repo', default = 'camotics-online')
  o = p.parse_args(args)
  stdin = lambda v: sys.stdin.read() if v == '-' else v
  url = lambda ref, rest = '': '/_issues/' + quote(ref, safe = '@') + rest
  call = lambda *a: client.call(*a)[1]

  if o.cmd in ('list', 'search'):
    q = dict(q = o.query, state = 'all') if o.cmd == 'search' else \
      {k: v for k, v in dict(project = o.project, label = o.label, state = 'all' if o.all else None).items() if v}
    issues = call('GET', '/_issues?' + urlencode(q, doseq = True))['issues']
    print('\n'.join(map(line, issues)) or 'No issues.')
  elif o.cmd == 'show': print(markdown(call('GET', url(o.ref))))
  elif o.cmd == 'new':
    d = {k: v for k, v in dict(title = o.title, project = o.project, labels = o.label, priority = o.priority,
      key = o.key, depends = o.depends, refs = o.ref, body = o.body and stdin(o.body)).items() if v}
    print(call('POST', '/_issues', dict(issue = d))['ref'])
  elif o.cmd == 'project' and o.pcmd == 'list':
    depth = {}
    for p in call('GET', '/_issues/projects')['projects']:
      k = depth[p['repo'], p['key']] = depth.get((p['repo'], p['parent']), -1) + 1
      if o.repo in (None, p['repo']):
        c = p['counts']
        print('  ' * k + f'{p["key"]}: {p["title"]} ({c["open"]} open)' +
          (f' [{p["state"]}]' if p['state'] else ''))
  elif o.cmd == 'project' and o.pcmd == 'delete': call('DELETE', '/_issues/projects/' + quote(o.key))
  elif o.cmd == 'project':
    d = {k: getattr(o, k) for k in ('parent', 'title', 'doc', 'next', 'state') if getattr(o, k)}
    if o.body: d['body'] = stdin(o.body)
    if d.get('state') == 'none': d['state'] = None
    if o.pcmd == 'new': call('POST', '/_issues/projects', dict(project = dict(d, key = o.key)))
    else: call('PATCH', '/_issues/projects/' + quote(o.key), dict(d, key = o.rename) if o.rename else d)
    print(getattr(o, 'rename', None) or o.key)  # only set has --rename
  elif o.cmd == 'export':
    json.dump(call('GET', '/_issues/export?repo=' + quote(o.repo), None, 120), sys.stdout, ensure_ascii = False)
    print()
  elif o.cmd == 'import':
    with open(o.file) as f: n = call('POST', '/_issues/import', json.load(f), 120)
    if 'dropped' not in n: return print(f'{n["projects"]} projects, {n["issues"]} issues')
    print(f'{n["repo"]}: {n["issues"]} issues, {n["events"]} events')
    for x in n['dropped']: print('dropped: ' + x)
  elif o.cmd == 'import-notes':
    notes, shots = {}, {}
    for f in [o.path] if o.path.endswith('.json') else \
        [os.path.join(o.path, f) for f in sorted(os.listdir(o.path)) if f.endswith('.json')]:
      site = os.path.basename(f)[:-5]
      with open(f) as fd: notes[site] = json.load(fd)['notes']
      for x in notes[site]:
        png = os.path.join(os.path.dirname(f), site, x['id'] + '.png')
        if os.path.exists(png):
          with open(png, 'rb') as fd: shots[x['id']] = base64.b64encode(fd.read()).decode()
    print(call('POST', '/_issues/import/notes', dict(notes = notes, shots = shots))['issues'], 'issues')
  elif o.cmd == 'import-gaps':
    with open(o.file) as f: n = call('POST', '/_issues/import/gaps', dict(repo = o.repo, text = f.read()))
    print(f'{n["projects"]} projects, {n["issues"]} issues')
  elif o.cmd == 'label' and o.lcmd == 'list':
    for x in call('GET', '/_issues/labels' + (o.repo and '?repo=' + quote(o.repo) or ''))['labels']:
      print(f'{x["repo"]} {x["name"]} {x["color"]}' + (f': {x["description"]}' if x['description'] else ''))
  elif o.cmd == 'label':
    path = f'/_issues/labels/{quote(o.repo)}/{quote(o.name)}'
    if o.lcmd == 'delete': return call('DELETE', path)
    call('PUT', path, {k: v for k, v in dict(name = o.rename, color = o.color, description = o.description).items()
      if v is not None})
    print(o.rename or o.name)
  elif o.cmd in WORK:
    call('POST', url(o.ref, '/' + o.cmd), {})
    print(line(call('GET', url(o.ref))))
  elif o.cmd == 'comment':
    if o.edit: call('PATCH', url(o.ref, f'/comments/{o.edit}'), dict(text = stdin(o.text)))
    else: call('POST', url(o.ref, '/comments'), dict(text = stdin(o.text)))
  elif o.cmd == 'set':
    i = call('GET', url(o.ref))
    d = {k: v for k, v in dict(priority = o.priority, title = o.title,
      body = o.body and stdin(o.body)).items() if v}
    for k, add in ('labels', o.label), ('depends', o.depends), ('refs', o.refs):
      if add: d[k] = i[k] + [x for x in add if x not in i[k]]
    print(line(call('PATCH', url(o.ref), d)))
  else:
    e = call('POST', url(o.ref, '/questions'), json.loads(stdin(o.questions)))
    if not o.wait: return print(e['id'])
    while True:
      a = next((x for x in call('GET', url(o.ref))['events']
        if x['kind'] in ('answer', 'withdrawn') and x['data']['question'] == e['id']), None)
      if a and a['kind'] == 'withdrawn': sys.exit(f'jmpdsk: question {e["id"]} withdrawn')
      if a: return print(json.dumps(dict(answers = a['data']['answers'], notes = a['data']['notes']), indent = 1))
      time.sleep(3)
