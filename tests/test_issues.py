'Issues store and API (IS1), progress from issues (IS3): python3 -m unittest discover tests'
import base64, contextlib, io, json, os, sqlite3, sys, tempfile, threading, unittest, unittest.mock, urllib.error, urllib.request

tmp = tempfile.TemporaryDirectory()
os.environ['JMPDSK_CONFIG'] = os.path.join(tmp.name, 'config')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from jmpdsk import auth, issues, workspace
from jmpdsk.handler import Handler, Server

PNG = b'\x89PNG\r\n\x1a\n' + b'0' * 16


class Issues(unittest.TestCase):
  maxDiff = None
  @classmethod
  def setUpClass(cls):
    workspace.path = os.path.join(tmp.name, 'ws.json')
    with open(workspace.path, 'w') as f:
      json.dump(dict(repos = {'site': {'prefix': 'CO', 'sites': ['localhost:3000']},
        'other': {'prefix': 'JD'}, 'plans': {}}), f)
    workspace.load()
    cls.server = Server(('127.0.0.1', 0), Handler)
    threading.Thread(target = cls.server.serve_forever, daemon = True).start()

  @classmethod
  def tearDownClass(cls): cls.server.shutdown()

  def call(self, method, path, body = None, session = None):
    data = body if isinstance(body, bytes) or body is None else json.dumps(body).encode()
    hs = {'Authorization': 'Bearer ' + auth.token(), **({'X-Jmpdsk-Session': session} if session else {})}
    req = urllib.request.Request(f'http://127.0.0.1:{self.server.server_address[1]}{path}', data,
      method = method, headers = hs)
    try:
      with urllib.request.urlopen(req) as r:
        return r.status, json.load(r) if r.headers['Content-Type'] == 'application/json' else r.read()
    except urllib.error.HTTPError as e: return e.code, json.load(e)

  def ok(self, *args, **kw):
    code, body = self.call(*args, **kw)
    self.assertEqual(code, 200, body)
    return body

  def test_issues(self):
    # A project tree under the repo
    self.ok('POST', '/_issues/projects', dict(project = dict(key = 'plan', parent = 'site', title = 'Plan')))
    self.ok('POST', '/_issues/projects', dict(project = dict(key = 'p1', parent = 'plan')))
    self.assertEqual(self.call('POST', '/_issues/projects', dict(project = dict(key = 'p1', parent = 'plan')))[0], 400)

    # Create, edit, comment
    a = self.ok('POST', '/_issues', dict(issue = dict(project = 'p1', title = 'Login', key = 'P1.1')))
    self.assertEqual((a['ref'], a['state'], a['author']), ('CO-1', 'open', 'owner'))
    b = self.ok('POST', '/_issues', dict(issue = dict(site = 'localhost:3000', title = 'Button', depends = ['CO-1'],
      anchor = dict(page = dict(url = 'http://localhost:3000/projects/198')))), session = 'agent-1')
    self.assertEqual((b['ref'], b['project'], b['author'], b['blocked']), ('CO-2', 'site', 'agent-1', True))
    self.assertEqual(self.ok('POST', '/_issues', dict(issue = dict(project = 'other', title = 'X')))['ref'], 'JD-1')
    self.assertEqual(self.ok('GET', '/_issues/P1.1@p1')['ref'], 'CO-1')
    self.ok('PATCH', '/_issues/CO-1', dict(title = 'Login page', priority = 'high', labels = ['auth']))
    self.ok('POST', '/_issues/CO-1/comments', dict(text = 'Needs a zebra'), session = 'agent-1')
    self.assertEqual(self.ok('PUT', '/_issues/CO-1/shots/s1.png', PNG)['url'], '/_issues/CO-1/shots/s1.png')
    self.assertEqual(self.ok('GET', '/_issues/CO-1/shots/s1.png'), PNG)
    self.assertEqual(self.call('PUT', '/_issues/CO-2/shots/s2.jpg', PNG)[0], 400)  # not a JPEG
    self.assertEqual(self.ok('PUT', '/_issues/CO-2/shots/s2.jpg', b'\xff\xd8\xff\xe0 jpeg')['name'], 's2.jpg')
    self.assertEqual(self.ok('GET', '/_issues/CO-2')['events'][-1]['data'], dict(name = 's2.jpg'))

    # Ask and answer
    q = self.ok('POST', '/_issues/CO-1/questions', dict(questions = [dict(question = 'Which?', header = 'H',
      options = [dict(label = 'A'), dict(label = 'B')], multiSelect = False)]), session = 'agent-1')
    self.assertEqual(self.ok('GET', '/_issues/CO-1')['questions'], 1)
    self.ok('POST', '/_issues/CO-1/answers', dict(question = q['id'], answers = {'Which?': 'A'}))
    self.assertEqual(self.ok('GET', '/_issues/CO-1')['questions'], 0)

    # Ready for review; the owner's comment sends it back, an agent's or one on a todo issue changes nothing;
    # closed, reopened: in progress again
    status = lambda ref: self.ok('GET', '/_issues/' + ref)['status']
    self.ok('POST', '/_issues/CO-1/review', session = 'agent-1')
    self.ok('POST', '/_issues/CO-1/comments', dict(text = 'Done'), session = 'agent-1')
    self.assertEqual(status('CO-1'), 'review')
    self.ok('POST', '/_issues/CO-1/comments', dict(text = 'Not yet'))
    self.assertEqual(status('CO-1'), 'doing')
    self.ok('POST', '/_issues/CO-2/comments', dict(text = 'Later'))
    self.assertEqual(status('CO-2'), 'todo')
    self.ok('POST', '/_issues/CO-1/review', session = 'agent-1')
    self.assertEqual(self.call('PATCH', '/_issues/CO-1', dict(state = 'closed'))[0], 400)
    i = self.ok('PATCH', '/_issues/CO-1', dict(state = 'closed', resolution = 'completed'))
    self.assertEqual(i['closed'], i['updated'])
    self.assertEqual(self.call('POST', '/_issues/CO-1/work', session = 'agent-1')[0], 400)
    self.assertFalse(self.ok('GET', '/_issues/CO-2')['blocked'])
    i = self.ok('PATCH', '/_issues/CO-1', dict(state = 'open'))
    self.assertEqual((i['state'], i['resolution'], i['status'], i['closed']), ('open', None, 'doing', None))
    self.assertTrue(self.ok('GET', '/_issues/CO-2')['blocked'])

    # The history has every step
    i = self.ok('GET', '/_issues/CO-1')
    self.assertEqual([(e['kind'], e['author']) for e in i['events']], [('created', 'owner'), ('edit', 'owner'),
      ('edit', 'owner'), ('edit', 'owner'), ('comment', 'agent-1'), ('image', 'owner'),
      ('question', 'agent-1'),
      ('answer', 'owner'), ('review', 'agent-1'), ('comment', 'agent-1'), ('comment', 'owner'), ('review', 'agent-1'),
      ('state', 'owner'), ('state', 'owner')])
    self.assertEqual({e['data']['field'] for e in i['events'] if e['kind'] == 'edit'}, {'title', 'priority', 'labels'})
    self.assertEqual(i['events'][-2]['data'], dict(old = 'open', new = 'closed', resolution = 'completed'))
    self.assertEqual((i['comments'], i['shots'][0]['name']), (3, 's1.png'))

    # Search, filters, the tree's counts
    ref = lambda q: [i['ref'] for i in self.ok('GET', '/_issues?' + q)['issues']]
    self.assertEqual(ref('q=zebra'), ['CO-1'])
    self.assertEqual(ref('project=plan'), ['CO-1'])
    self.assertEqual(ref('site=localhost:3000&page=/projects/198'), ['CO-2'])
    self.assertEqual(ref('label=auth&state=all'), ['CO-1'])
    self.assertEqual(self.call('GET', '/_issues?q=%22')[0], 400)
    ps = {p['key']: p for p in self.ok('GET', '/_issues/projects')['projects']}
    self.assertEqual((ps['site']['prefix'], ps['plan']['counts']['open'], ps['site']['counts']['open']), ('CO', 1, 2))

  def test_notes_gaps(self):
    # A note: the owner's issue with its anchor, reply, screenshot and times
    note = dict(id = 'n1', status = 'fixed', priority = 'high', type = 'visual', text = 'Gap\n\nToo wide',
      reply = 'Narrowed', page = dict(url = 'http://localhost:3000/p/1'), anchor = dict(selector = 'b'),
      created = '2026-12-01T10:00:00Z', updated = '2026-12-02T10:00:00Z')
    data = dict(notes = {'localhost:3000': [note]}, shots = dict(n1 = base64.b64encode(PNG).decode()))
    self.assertEqual(self.ok('POST', '/_issues/import/notes', data), dict(issues = 1))
    self.assertEqual(self.call('POST', '/_issues/import/notes', data)[0], 400)
    i = self.ok('GET', '/_issues?site=localhost:3000&page=/p/1')['issues'][0]
    i = self.ok('GET', '/_issues/' + i['ref'])
    self.assertEqual({k: i[k] for k in ('title', 'body', 'labels', 'priority', 'state', 'status', 'author', 'created',
      'updated')},
      dict(title = 'Gap', body = 'Too wide', labels = ['visual'], priority = 'high', state = 'open', status = 'review',
        author = 'owner', created = note['created'], updated = note['updated']))
    self.assertEqual((i['anchor']['selector'], i['shots'][0]['name']), ('b', 'n1.png'))
    self.assertEqual([(e['kind'], e['author']) for e in i['events']], [('created', 'owner'), ('image', 'owner'),
      ('review', 'agent'), ('comment', 'agent')])

    # UI gaps: areas as projects, items as issues, sub-items as children
    text = '# UI gaps\n\n## General {#general}\n\nFeedback:\n\nGo on\n\n## CAM {#cam}\n\n- doc: /site/cam.html\n\n' \
      'Feedback:\n\n### Ops {#cam-ops}\n\n- size: S\n- recommend: build\n- pick:\n\nOps text.\n\nFeedback:\n\nYes\n\n' \
      '#### Chamfer {#cam-chamfer}\n\n- pick: later\n\nFeedback:\n\n#### Drill {#cam-drill}\n\n- pick: drop\n\n' \
      'Feedback:\n\n## Questions {#questions}\n\nAsked in waves.\n\nFeedback:\n\n### Which? {#q-which}\n\n- recommend: A\n\nFeedback:\n\nA\n'
    data = dict(repo = 'other', text = text)
    self.assertEqual(self.ok('POST', '/_issues/import/gaps', data), dict(projects = 3, issues = 5))
    self.assertEqual(self.call('POST', '/_issues/import/gaps', data)[0], 400)
    ps = {p['key']: p for p in self.ok('GET', '/_issues/projects')['projects']}
    cam = ps['gaps-cam']
    self.assertEqual(ps['gaps-questions']['body'], 'Asked in waves.')
    self.assertEqual((cam['parent'], cam['title'], cam['doc']), ('other', 'CAM', '/site/cam.html'))
    get = lambda k, p = 'cam': self.ok('GET', f'/_issues/{k}@gaps-{p}')
    ops, ch, dr, q = get('cam-ops'), get('cam-chamfer'), get('cam-drill'), get('q-which', 'questions')
    self.assertEqual((ops['size'], ops['labels'], ops['body'], ops['state'], ops['children']),
      ('S', ['feature'], 'Ops text.', 'open', [ch['ref'], dr['ref']]))
    self.assertEqual([(e['author'], e['data']['text']) for e in ops['events'] if e['kind'] == 'comment'],
      [('agent', 'recommend: build'), ('owner', 'Yes')])
    self.assertEqual((ch['parent'], ch['labels'], ch['state']), (ops['ref'], ['feature', 'later'], 'open'))
    self.assertEqual((dr['state'], dr['resolution']), ('closed', 'not planned'))
    self.assertEqual((q['labels'], q['state'], q['resolution']), (['decision'], 'closed', 'completed'))
    g = self.ok('GET', '/_issues?project=gaps-general')['issues'][0]
    self.assertEqual((g['title'], g['comments']), ('General feedback', 1))

  def test_progress(self):
    # Import, then build the same progress.json back
    doc = '/plans/docs/plan.html'
    data = dict(projects = [dict(id = 'pl-1', repo = 'plans', title = 'Phase 1', doc = doc + '#milestones', next = 'A2',
      lanes = [['A', 'App', 'app']], edges = [['A1', 'A2']], items = [
        dict(id = 'A1', title = 'Login', state = 'done', date = '2026-11-14', note = 'N', lane = 'A', col = 0),
        dict(id = 'A2', title = 'Jobs', parts = {'J': ['server', 'doing'], 'U': ['ui', 'todo']}),
        dict(id = 'A3', title = 'Later', state = 'todo', opt = True)]),
      dict(id = 'pl-2', repo = 'plans', title = 'Report', doc = '/plans/docs/r.html', state = 'report', items = [])],
      decisions = {doc: [dict(id = 'Q1', q = 'Which host?', state = 'open', text = 'T', when = 'A3',
        options = ['A', 'B'], recommend = 'A', layers = 'saas'),
        dict(id = 'D1', q = 'Auth', state = 'settled', choice = 'cbang', rejected = 'own', date = '2026-11-20')]})
    self.assertEqual(self.ok('POST', '/_issues/import', data), dict(projects = 2, issues = 7))
    self.assertEqual(self.call('POST', '/_issues/import', data)[0], 400)
    out = self.ok('GET', '/_issues/progress')  # with test_issues' projects
    self.assertEqual(dict(out, projects = [p for p in out['projects'] if p['id'][:3] == 'pl-']), data)
    self.assertTrue(self.ok('GET', '/_issues/A3@pl-1')['blocked'])
    a2 = self.ok('GET', '/_issues/A2@pl-1')
    self.assertEqual((a2['state'], a2['status']), ('open', 'doing'))  # its parts'

    # Served at /_/progress.json: doing, review done unconfirmed
    item = lambda: self.ok('GET', '/_/progress.json')['projects'][-2]['items'][2]
    self.ok('POST', '/_issues/A3@pl-1/work')
    self.assertEqual(item(), dict(id = 'A3', title = 'Later', state = 'doing', opt = True, date = issues.now()[:10]))
    self.ok('POST', '/_issues/A3@pl-1/review')
    self.assertEqual(item(),
      dict(id = 'A3', title = 'Later', state = 'done', unconfirmed = True, opt = True, date = issues.now()[:10]))

  def test_rollup(self):
    # A parent's state follows its children's, up the tree, as the change's author; its status is theirs
    new = lambda **d: self.ok('POST', '/_issues', dict(issue = dict(project = 'plans', title = 'T', **d)))['ref']
    state = lambda ref: tuple(self.ok('GET', '/_issues/' + ref)[k] for k in ('state', 'resolution', 'status'))
    g, p = new(), new()
    a, b = new(parent = p), new(parent = p)
    self.assertEqual(state(p), ('open', None, 'todo'))
    e = self.ok('POST', f'/_issues/{b}/work', session = 'agent-2')
    self.assertEqual((e['kind'], e['author'], e['data']), ('work', 'agent-2', dict(session = 'agent-2')))
    self.assertEqual(self.ok('GET', '/_issues/' + b)['session'], 'agent-2')
    self.assertEqual(state(p), ('open', None, 'doing'))
    self.ok('POST', f'/_issues/{a}/review')
    self.ok('PATCH', '/_issues/' + b, dict(state = 'closed', resolution = 'not planned'))
    self.assertEqual(state(p), ('open', None, 'review'))
    self.ok('PATCH', '/_issues/' + p, dict(parent = g))
    self.assertEqual(state(g), ('open', None, 'review'))
    self.ok('PATCH', '/_issues/' + a, dict(state = 'closed', resolution = 'completed'), session = 'agent-2')
    self.assertEqual((state(p), state(g)), (('closed', 'completed', 'done'),) * 2)
    self.assertEqual(self.ok('GET', '/_issues/' + g)['events'][-1]['author'], 'agent-2')
    self.ok('PATCH', '/_issues/' + a, dict(state = 'open'))
    self.assertEqual((state(a), state(p), state(g)), (('open', None, 'doing'),) * 3)
    self.ok('PATCH', '/_issues/' + a, dict(parent = None))
    self.assertEqual(state(g), ('closed', 'not planned', 'dropped'))
    self.assertEqual(self.call('PATCH', '/_issues/' + g, dict(parent = p))[0], 400)

  def test_decision(self):
    # Answering a decision's question closes it as completed, after the answer
    for label, want in ('decision', ('closed', 'completed')), ('task', ('open', None)):
      ref = self.ok('POST', '/_issues', dict(issue = dict(project = 'plans', title = 'Which?', labels = [label])))['ref']
      q = self.ok('POST', f'/_issues/{ref}/questions', dict(questions = [dict(question = 'Which?')]))
      self.ok('POST', f'/_issues/{ref}/answers', dict(question = q['id'], answers = {'Which?': 'A'}))
      i = self.ok('GET', '/_issues/' + ref)
      self.assertEqual((i['state'], i['resolution']), want)
      self.assertEqual([e['kind'] for e in i['events']][2:], ['answer', 'state'] if label == 'decision' else ['answer'])

  def test_withdraw(self):
    # A withdrawn question is no longer open, stays in the thread and can't be answered
    ref = self.ok('POST', '/_issues', dict(issue = dict(project = 'plans', title = 'Q', labels = ['decision'])))['ref']
    q = self.ok('POST', f'/_issues/{ref}/questions', dict(questions = [dict(question = 'Which?')]))
    self.assertEqual(self.ok('GET', '/_issues/' + ref)['questions'], 1)
    self.ok('POST', f'/_issues/{ref}/withdrawals', dict(question = q['id']))
    i = self.ok('GET', '/_issues/' + ref)
    self.assertEqual((i['questions'], i['state'], i['events'][-1]['kind']), (0, 'open', 'withdrawn'))
    self.assertEqual(self.call('POST', f'/_issues/{ref}/answers', dict(question = q['id'], answers = {}))[0], 400)

  def test_errors(self):
    self.assertEqual(self.call('GET', '/_issues/CO-99')[0], 404)
    self.assertEqual(self.call('POST', '/_issues', dict(issue = dict(project = 'site')))[0], 400)
    self.assertIn('error', self.call('POST', '/_issues', dict(issue = dict(project = 'site', title = 'T',
      priority = 'nope')))[1])

  def test_labels(self):
    # Per repo, seeded; made by their first use; renamed and deleted on the issues; filters AND
    names = lambda r: [x['name'] for x in self.ok('GET', '/_issues/labels?repo=' + r)['labels']]
    self.assertIn('bug', names('other'))
    a = self.ok('POST', '/_issues', dict(issue = dict(project = 'other', title = 'L', labels = ['bug', 'fresh'])))
    b = self.ok('POST', '/_issues', dict(issue = dict(project = 'other', title = 'L', labels = ['bug'])))
    fresh = next(x for x in self.ok('GET', '/_issues/labels?repo=JD')['labels'] if x['name'] == 'fresh')
    self.assertEqual(fresh, dict(repo = 'other', name = 'fresh', color = issues.COLOR, description = ''))
    ref = lambda q: [i['ref'] for i in self.ok('GET', '/_issues?repo=other&' + q)['issues']]
    self.assertEqual(ref('label=bug&label=fresh'), [a['ref']])
    self.ok('PUT', '/_issues/labels/other/bug', dict(name = 'defect', color = '#ff0000'))
    self.assertEqual(self.ok('GET', '/_issues/' + a['ref'])['labels'], ['defect', 'fresh'])
    self.assertEqual(self.call('PUT', '/_issues/labels/other/defect', dict(name = 'fresh'))[0], 400)
    self.assertEqual(self.call('PUT', '/_issues/labels/other/x', dict(color = 'red'))[0], 400)
    self.ok('DELETE', '/_issues/labels/other/defect')
    self.assertEqual((self.ok('GET', '/_issues/' + b['ref'])['labels'], 'defect' in names('other')), ([], False))
    self.assertIn('bug', names('site'))

  def test_project_edit(self):
    # No title: the key, also after a rename; a rename keeps the issues; a delete moves them up
    keys = lambda: {p['key']: p for p in self.ok('GET', '/_issues/projects')['projects'] if p['repo'] == 'other'}
    self.ok('POST', '/_issues/projects', dict(project = dict(key = 'wrng', parent = 'other', title = None)))
    self.ok('POST', '/_issues/projects', dict(project = dict(key = 'kid', parent = 'wrng')))
    a = self.ok('POST', '/_issues', dict(issue = dict(project = 'wrng', title = 'T', key = 'W1')))
    self.assertEqual(self.ok('PATCH', '/_issues/projects/wrng', dict(key = 'right'))['title'], 'right')
    self.assertEqual(self.ok('GET', '/_issues/W1@right')['ref'], a['ref'])
    self.assertEqual(keys()['kid']['parent'], 'right')
    self.ok('DELETE', '/_issues/projects/right')
    self.assertEqual((keys()['kid']['parent'], 'right' in keys()), ('other', False))
    self.assertEqual(self.ok('GET', '/_issues/' + a['ref'])['project'], 'other')
    self.assertEqual(self.call('DELETE', '/_issues/projects/other')[0], 400)

  def test_repos(self):
    # Project keys are per repo: bare keys resolve in context or when unique, R/key always
    for r in 'site', 'other': self.ok('POST', '/_issues/projects', dict(project = dict(key = 'twin', parent = r)))
    code, e = self.call('POST', '/_issues', dict(issue = dict(project = 'twin', title = 'T')))
    self.assertEqual((code, e['error']), (400, 'project twin: which one? CO/twin, JD/twin'))
    a = self.ok('POST', '/_issues', dict(issue = dict(project = 'JD/twin', title = 'T', key = 'K1')))
    b = self.ok('POST', '/_issues', dict(issue = dict(project = 'twin', repo = 'site', title = 'T', key = 'K1')))
    self.assertEqual((a['ref'][:3], b['ref'][:3], a['project'], a['repo']), ('JD-', 'CO-', 'twin', 'other'))
    self.assertEqual(self.ok('GET', '/_issues/K1@CO/twin')['ref'], b['ref'])
    self.assertEqual(self.ok('GET', '/_issues/K1@twin?repo=other')['ref'], a['ref'])
    self.assertEqual(self.call('GET', '/_issues/K1@twin')[0], 400)
    self.ok('POST', '/_issues/K1@JD/twin/comments', dict(text = 'Hi'))
    c = self.ok('POST', '/_issues', dict(issue = dict(project = 'other', title = 'T')))
    self.assertEqual(self.ok('PATCH', '/_issues/' + c['ref'], dict(project = 'twin'))['project'], 'twin')  # its repo's
    self.assertEqual(self.ok('PATCH', '/_issues/projects/CO/twin', dict(key = 'cam'))['repo'], 'site')
    self.assertEqual(self.ok('GET', '/_issues/' + b['ref'])['project'], 'cam')

  def test_repo_changes(self):
    # A removed repo's issues are kept but hidden; a new prefix renames a repo's issues
    def sync(rs):
      with issues.lock:
        workspace.repos = rs
        issues.connect()
    self.ok('POST', '/_issues/projects', dict(project = dict(key = 'gone', parent = 'plans')))
    a = self.ok('POST', '/_issues', dict(issue = dict(project = 'gone', title = 'Zanzibar', key = 'G1')))['ref']
    b = self.ok('POST', '/_issues', dict(issue = dict(project = 'other', title = 'Y', depends = [a])))['ref']
    rs = dict(workspace.repos)
    try:
      sync({k: v for k, v in rs.items() if k != 'plans'})
      self.assertEqual(self.call('GET', '/_issues/' + a)[0], 404)
      self.assertEqual(self.call('GET', '/_issues/G1@gone')[0], 404)
      self.assertEqual(self.ok('GET', '/_issues?q=Zanzibar')['issues'], [])
      self.assertNotIn('plans', [i['repo'] for i in self.ok('GET', '/_issues?state=all')['issues']])
      self.assertFalse({'plans', 'gone'} & {p['key'] for p in self.ok('GET', '/_issues/projects')['projects']})
      self.assertNotIn('gone', [p['id'] for p in self.ok('GET', '/_issues/progress')['projects']])
      self.assertEqual(self.ok('GET', '/_issues/' + b)['depends'], [])
      sync(dict(rs, other = dict(rs['other'], prefix = 'XX'), plans = dict(rs['plans'], prefix = 'JD')))
      self.assertEqual(self.ok('GET', '/_issues/' + b.replace('JD', 'XX'))['depends'], ['JD' + a[a.index('-'):]])
    finally: sync(rs)
    self.assertEqual(self.ok('GET', '/_issues/' + a)['title'], 'Zanzibar')

  def test_comment_edit(self):
    # The owner edits any comment, an agent its own; old texts kept; the description's last edit shown
    ref = self.ok('POST', '/_issues', dict(issue = dict(project = 'plans', title = 'C')))['ref']
    c = self.ok('POST', f'/_issues/{ref}/comments', dict(text = 'first quokka'), session = 'agent-1')
    url = f'/_issues/{ref}/comments/{c["id"]}'
    self.assertEqual(self.call('PATCH', url, dict(text = 'x'), session = 'agent-2')[0], 403)
    self.ok('PATCH', url, dict(text = 'second wombat'), session = 'agent-1')
    e = self.ok('PATCH', url, dict(text = 'third'))
    self.assertEqual([(x['by'], x['old']) for x in e['data']['edits']],
      [('agent-1', 'first quokka'), ('owner', 'second wombat')])
    self.assertEqual((e['author'], e['data']['text'], e['data']['edited']),
      ('agent-1', 'third', e['data']['edits'][-1]['at']))
    self.assertEqual(self.ok('GET', '/_issues?q=wombat')['issues'], [])
    self.assertIsNone(self.ok('GET', '/_issues/' + ref)['edited'])
    i = self.ok('PATCH', '/_issues/' + ref, dict(body = 'B'), session = 'agent-2')
    self.assertEqual((i['editor'], bool(i['edited'])), ('agent-2', True))

  def test_session(self):
    ref = self.ok('POST', '/_issues', dict(issue = dict(project = 'plans', title = 'S')))['ref']
    self.ok('POST', f'/_issues/{ref}/sessions', dict(id = 'abc', title = 'Discuss'), session = 'agent-1')
    e = self.ok('GET', '/_issues/' + ref)['events'][-1]
    self.assertEqual((e['kind'], e['author'], e['data']), ('session', 'agent-1', dict(id = 'abc', title = 'Discuss')))

  def cli(self, args):
    out, env = io.StringIO(), dict(JMPDSK_URL = f'http://127.0.0.1:{self.server.server_address[1]}')
    with unittest.mock.patch.dict(os.environ, env), contextlib.redirect_stdout(out): issues.cli(args)
    return out.getvalue()

  @contextlib.contextmanager
  def store(self, name, repos):
    'A fresh store, of a workspace in folder name with repos.'
    old, ws = workspace.path, os.path.join(tmp.name, name, 'ws.json')
    os.makedirs(os.path.dirname(ws))
    with open(ws, 'w') as f: json.dump(dict(repos = repos), f)
    with issues.lock:
      workspace.path = ws
      workspace.load()
    try: yield ws
    finally:
      with issues.lock:
        workspace.path = old
        workspace.load()
        issues.connect()

  def test_export_import(self):
    # A repo's issues move to a fresh store as they were; links outside the file are dropped
    repos = dict(jd = dict(prefix = 'JD'), co = dict(prefix = 'CO'))
    with self.store('xa', repos):
      self.ok('POST', '/_issues/projects', dict(project = dict(key = 'plan', parent = 'jd', title = 'Plan', doc = '/jd/p.html')))
      self.ok('POST', '/_issues/projects', dict(project = dict(key = 'p1', parent = 'plan', state = 'paused')))
      self.ok('PATCH', '/_issues/projects/jd', dict(next = 'Ship'))
      self.ok('PUT', '/_issues/labels/jd/bug', dict(color = '#000000'))
      self.ok('POST', '/_issues', dict(issue = dict(project = 'co', title = 'Other')))
      self.ok('POST', '/_issues', dict(issue = dict(project = 'p1', title = 'Login', key = 'L1', labels = ['bug'])))
      self.ok('PUT', '/_issues/JD-1/shots/s1.png', PNG)
      self.ok('POST', '/_issues', dict(issue = dict(project = 'plan', title = 'Form', parent = 'JD-1',
        depends = ['JD-1', 'CO-1'], refs = ['/jd/p.html', 'CO-1', 'JD-1'])), session = 'agent-1')
      c = self.ok('POST', '/_issues/JD-2/comments', dict(text = 'kangaroo'), session = 'agent-1')
      self.ok('PATCH', f'/_issues/JD-2/comments/{c["id"]}', dict(text = 'platypus'))
      q = self.ok('POST', '/_issues/JD-2/questions', dict(questions = [dict(question = 'Which?')]), session = 'agent-1')
      self.ok('POST', '/_issues/JD-2/answers', dict(question = q['id'], answers = {'Which?': 'A'}))
      self.ok('POST', '/_issues/JD-2/work', session = 'agent-1')
      self.ok('PATCH', '/_issues/JD-2', dict(state = 'closed', resolution = 'completed'))
      a = json.loads(self.cli(['export', 'JD']))
    f = os.path.join(tmp.name, 'jd.json')
    with open(f, 'w') as fd: json.dump(a, fd)
    with self.store('xb', dict(jd = dict(prefix = 'JD'))):
      self.assertEqual(self.cli(['import', f]),
        'jd: 2 issues, 9 events\ndropped: JD-2 depends on CO-1\ndropped: JD-2 refs CO-1\n')
      self.assertIn('has issues', self.call('POST', '/_issues/import', a)[1]['error'])
      b = self.ok('GET', '/_issues/export?repo=jd')
      self.assertEqual(self.ok('GET', '/_issues/JD-1/shots/s1.png'), PNG)
      self.assertEqual([i['ref'] for i in self.ok('GET', '/_issues?q=platypus&state=all')['issues']], ['JD-2'])

    def norm(x):  # event ids as their place in the thread
      x = json.loads(json.dumps(x))
      del x['exported']
      for i in x['issues']:
        at = {e['id']: k for k, e in enumerate(i['events'])}
        for e in i['events']:
          e['id'] = at[e['id']]
          if e['kind'] == 'answer': e['data']['question'] = at[e['data']['question']]
      return x
    a['issues'][1].update(depends = ['JD-1'], refs = ['/jd/p.html', 'JD-1'])
    self.assertEqual(norm(b), norm(a))

  def test_delete_repo(self):
    # Deleting a repo's issues removes all of that repo and nothing of the others
    with self.store('xc', dict(jd = dict(prefix = 'JD'), co = dict(prefix = 'CO'))) as ws:
      self.ok('POST', '/_issues/projects', dict(project = dict(key = 'plan', parent = 'jd')))
      self.ok('POST', '/_issues', dict(issue = dict(project = 'plan', title = 'Gone', labels = ['x'])))
      self.ok('POST', '/_issues/JD-1/comments', dict(text = 'bye'))
      self.ok('PUT', '/_issues/JD-1/shots/s1.png', PNG)
      self.ok('POST', '/_issues', dict(issue = dict(project = 'co', title = 'Stays', depends = ['JD-1'])))
      self.ok('PUT', '/_issues/CO-1/shots/s1.png', PNG)
      before = self.ok('GET', '/_issues/CO-1')
      jd = issues.find('JD-1')
      self.assertEqual(self.ok('DELETE', '/_issues/repos/jd'), dict(repo = 'jd', issues = 1))
      with open(ws) as f: self.assertEqual(list(json.load(f)['repos']), ['co'])
      db = issues.db
      self.assertEqual([db.execute(f'SELECT count(*) FROM {t} WHERE repo = ?', ('jd',)).fetchone()[0]
        for t in ('issues', 'projects', 'labels')], [0, 0, 0])
      self.assertEqual([db.execute(f'SELECT count(*) FROM {t} WHERE {c} NOT IN (SELECT id FROM issues)').fetchone()[0]
        for t, c in (('events', 'issue'), ('refs', 'issue'), ('shots', 'issue'), ('deps', 'issue'),
          ('deps', 'depends_on'), ('search', 'rowid'))], [0] * 6)
      self.assertFalse(os.path.exists(issues.shot_file(jd, 's1.png')))
      after = self.ok('GET', '/_issues/CO-1')
      self.assertEqual(after.pop('depends'), [])
      self.assertEqual(after, {k: v for k, v in before.items() if k not in ('depends', 'blocked')} | {'blocked': False})
      self.assertEqual(self.ok('GET', '/_issues/CO-1/shots/s1.png'), PNG)
      self.assertTrue(self.ok('GET', '/_issues/labels?repo=co')['labels'])

  def test_upgrade(self):
    # A version 2 store: projects get their repo, types become labels, area labels go, decisions still close
    old, ws = workspace.path, os.path.join(tmp.name, 'v2', 'ws.json')
    os.makedirs(os.path.join(tmp.name, 'v2', 'ws.issues'))
    with open(ws, 'w') as f: json.dump(dict(repos = {'site': {'prefix': 'CO'}}), f)
    db = sqlite3.connect(os.path.join(tmp.name, 'v2', 'ws.issues', 'issues.db'))
    db.executescript(V2 + """
      INSERT INTO projects(id, key, parent, prefix) VALUES(1, 'site', NULL, 'CO'), (2, 'gaps-cam', 1, NULL),
        (3, 'sub', 2, NULL);
      INSERT INTO issues(id, repo, n, project, title, body, type, labels, state) VALUES
        (1, 'site', 1, 3, 'Which mill?', '', 'decision', '["cam", "later"]', 'open'),
        (2, 'site', 2, 2, 'Pocket', '', 'task', '[]', 'open');
      INSERT INTO events(issue, kind, data) VALUES(1, 'question', '{"questions": [{"question": "Which?"}]}');
      INSERT INTO search(rowid, title, body, comments) VALUES(1, 'Which mill?', '', ''), (2, 'Pocket', '', '');""")
    db.close()
    try:
      with issues.lock:
        workspace.path = ws
        workspace.load()
        issues.connect()
      self.assertEqual(issues.db.execute('PRAGMA user_version').fetchone()[0], issues.VERSION)
      # Moved from beside the workspace file
      self.assertFalse(os.path.exists(os.path.join(tmp.name, 'v2', 'ws.issues')))
      self.assertEqual(issues.path, os.path.join(tmp.name, 'v2', '.jmpdsk', 'issues.db'))
      ps = {p['key']: p['repo'] for p in self.ok('GET', '/_issues/projects')['projects']}
      self.assertEqual(ps, dict(site = 'site', **{'gaps-cam': 'site'}, sub = 'site'))
      i = self.ok('GET', '/_issues/CO-1')
      self.assertEqual((i['labels'], 'type' in i), (['decision', 'later'], False))
      self.assertEqual(self.ok('GET', '/_issues/CO-2')['labels'], ['task'])
      ls = {x['name']: x['color'] for x in self.ok('GET', '/_issues/labels?repo=site')['labels']}
      self.assertEqual((set(issues.LABELS) | {'later'}, ls['later']), (set(ls), issues.COLOR))
      self.assertEqual([x['ref'] for x in self.ok('GET', '/_issues?q=mill')['issues']], ['CO-1'])
      self.ok('POST', '/_issues/CO-1/answers', dict(question = 1, answers = {'Which?': 'A'}))
      self.assertEqual(self.ok('GET', '/_issues/CO-1')['state'], 'closed')
    finally:
      with issues.lock:
        workspace.path = old
        workspace.load()
        issues.connect()

  def test_upgrade_states(self):
    # A version 3 store: doing and done become open with a work or review event by the state event that set
    # them; resolutions are GitHub's; old state events stay; closed the time of the last close, else updated
    old, ws = workspace.path, os.path.join(tmp.name, 'v3', 'ws.json')
    os.makedirs(os.path.join(tmp.name, 'v3', 'ws.issues'))
    with open(ws, 'w') as f: json.dump(dict(repos = {'site': {'prefix': 'CO'}}), f)
    db = sqlite3.connect(os.path.join(tmp.name, 'v3', 'ws.issues', 'issues.db'))
    db.executescript(issues.SCHEMA.replace(f'user_version = {issues.VERSION}', 'user_version = 3')
      .replace(' closed TEXT,', '') + """
      INSERT INTO projects(id, repo, key, prefix) VALUES(1, 'site', 'site', 'CO');
      INSERT INTO issues(id, repo, n, project, title, labels, state, resolution, author, created, updated) VALUES
        (1, 'site', 1, 1, 'Doing', '[]', 'doing', NULL, 'owner', 't0', 't3'),
        (2, 'site', 2, 1, 'Done', '[]', 'done', NULL, 'owner', 't0', 't4'),
        (3, 'site', 3, 1, 'Fixed', '[]', 'closed', 'fixed', 'owner', 't0', 't0'),
        (4, 'site', 4, 1, 'Dropped', '[]', 'closed', 'dropped', 'owner', 't0', 't0'),
        (5, 'site', 5, 1, 'Open', '[]', 'open', NULL, 'owner', 't0', 't0');
      INSERT INTO events(issue, at, author, kind, data) VALUES
        (1, 't1', 'agent-1', 'state', '{"old": "open", "new": "doing", "resolution": null}'),
        (1, 't2', 'agent-2', 'state', '{"old": "open", "new": "doing", "resolution": null}'),
        (3, 't1', 'owner', 'state', '{"old": "open", "new": "closed", "resolution": "fixed"}');""")
    db.close()
    try:
      with issues.lock:
        workspace.path = ws
        workspace.load()
        issues.connect()
      got = {i['ref']: (i['state'], i['resolution'], i['status'], i['closed'])
        for i in self.ok('GET', '/_issues?state=all')['issues']}
      self.assertEqual(got, {'CO-1': ('open', None, 'doing', None), 'CO-2': ('open', None, 'review', None),
        'CO-3': ('closed', 'completed', 'done', 't1'), 'CO-4': ('closed', 'not planned', 'dropped', 't0'),
        'CO-5': ('open', None, 'todo', None)})
      e = lambda ref: [(x['at'], x['author'], x['kind'], x['data']) for x in self.ok('GET', '/_issues/' + ref)['events']]
      self.assertEqual(e('CO-1')[-2:], [('t2', 'agent-2', 'state', dict(old = 'open', new = 'doing', resolution = None)),
        ('t2', 'agent-2', 'work', dict(session = None))])
      self.assertEqual(e('CO-2'), [('t4', 'owner', 'review', {})])
    finally:
      with issues.lock:
        workspace.path = old
        workspace.load()
        issues.connect()

  def test_cli(self):
    # jmpdsk issue work and review: the agent's session on the event; the line shows the status
    ref = self.ok('POST', '/_issues', dict(issue = dict(project = 'plans', title = 'W')))['ref']
    env = dict(JMPDSK_URL = f'http://127.0.0.1:{self.server.server_address[1]}', CLAUDE_CODE_SESSION_ID = 'agent-3')
    for cmd, st in ('work', 'doing'), ('review', 'review'):
      out = io.StringIO()
      with unittest.mock.patch.dict(os.environ, env), contextlib.redirect_stdout(out): issues.cli([cmd, ref])
      self.assertEqual(out.getvalue(), f'{ref} open/{st} normal: W\n')
    self.assertEqual([(x['kind'], x['data']) for x in self.ok('GET', '/_issues/' + ref)['events']][1:],
      [('work', dict(session = 'agent-3')), ('review', {})])


V2 = """CREATE TABLE projects(id INTEGER PRIMARY KEY, key TEXT NOT NULL UNIQUE, parent INTEGER, prefix TEXT,
  title TEXT, body TEXT, doc TEXT, state TEXT, next TEXT, chart TEXT, sites TEXT);
CREATE TABLE issues(id INTEGER PRIMARY KEY, repo TEXT NOT NULL, n INTEGER NOT NULL,
  project INTEGER NOT NULL, key TEXT, parent INTEGER, title TEXT NOT NULL, body TEXT, type TEXT,
  priority TEXT, size TEXT, labels TEXT, state TEXT, resolution TEXT, anchor TEXT, chart TEXT,
  author TEXT, created TEXT, updated TEXT, UNIQUE(repo, n), UNIQUE(project, key));
CREATE TABLE deps(issue INTEGER, depends_on INTEGER, PRIMARY KEY(issue, depends_on));
CREATE TABLE refs(issue INTEGER, ref TEXT, PRIMARY KEY(issue, ref));
CREATE TABLE events(id INTEGER PRIMARY KEY, issue INTEGER NOT NULL, at TEXT, author TEXT, kind TEXT, data TEXT);
CREATE TABLE shots(issue INTEGER, name TEXT, created TEXT, PRIMARY KEY(issue, name));
CREATE VIRTUAL TABLE search USING fts5(title, body, comments);
PRAGMA user_version = 2;"""


if __name__ == '__main__': unittest.main()
