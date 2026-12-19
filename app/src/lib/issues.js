// Issues (/_issues): the project tree, what waits on the owner, search, and
// issue references (CO-12) as links.  An issue's tab item is "issue:<ref>",
// a new issue's page "issue-new:<project>", a repo's list of issues "issues:<repo>",
// the board "board" or "board:<repo>".
import {computed, reactive, shallowRef} from 'vue'
import {esc, memo} from './format.js'
import {addTab, closeTab, layout, select, tabOf} from './layout.js'
import {linkFiles} from './files.js'
import {fail, openDialog, tell} from './dialog.js'
import ProjectDialog from '../components/ProjectDialog.vue'
import LabelsDialog from '../components/LabelsDialog.vue'
import ProjectsDialog from '../components/ProjectsDialog.vue'

export const projects = shallowRef([])  // flat, parents first
export const active = shallowRef([])    // every open issue
export const changes = shallowRef({})   // the last issues event: {ref} or {project}
export const titles = reactive({})      // by ref, for tab titles
export const labelDefs = reactive({})   // by repo: [{name, color, description}]
export const PRIORITIES = ['high', 'normal', 'low']
export const SIZES = ['', 'S', 'M', 'L']

// JSON in and out (a file goes out as is); errors come back as {error}
export const api = (url, method = 'GET', body) => fetch(url, {method,
  body: body instanceof Blob ? body : body && JSON.stringify(body)})
  .then(r => /json/.test(r.headers.get('Content-Type')) ? r.json() : {error: `${r.status} ${r.statusText}`})
  .catch(e => ({error: e.message}))

const remember = l => l.forEach(i => titles[i.ref] = i.title)
export const list = params => api('/_issues?' + new URLSearchParams(params)).then(r => {
  if (r.issues) remember(r.issues)
  return r
})

const loadProjects = () => api('/_issues/projects').then(r => r.projects && (projects.value = r.projects))
const load = () => {
  loadProjects()
  Object.keys(labelDefs).forEach(loadLabels)
  list({}).then(r => r.issues && (active.value = r.issues))
}

export function onIssues(e) {
  changes.value = e
  load()
}
load()

// The workspace's repos (top-level projects) and their prefixes
export const repos = computed(() => projects.value.filter(p => p.prefix))
const refRe = computed(() => repos.value.length &&
  new RegExp(`(<(pre|code|a)\\b[\\s\\S]*?</\\2>|<[^>]*>)|\\b(?:${repos.value.map(r => r.prefix).join('|')})-\\d+\\b`, 'g'))

// References in html (not in tags, pre, code or links) become links that open the issue's tab;
// file paths too (lib/files.js)
const refs = memo(html => refRe.value ? html.replace(refRe.value, (m, tag) => tag ? m :
  `<a class="ag-ref" href="/#view=${encodeURIComponent('issue:' + m)}" target="_blank">${m}</a>`) : html, () => refRe.value)
export const linkRefs = html => linkFiles(refs(html))
export const linkText = text => linkRefs(esc(text))

// The projects under key, depth first: {p, d}, its children at depth 0
export function projectTree(key) {
  const out = [], walk = (key, d) => projects.value.filter(p => p.parent === key)
    .forEach(p => {out.push({p, d}); walk(p.key, d + 1)})
  walk(key, 0)
  return out
}
// A repo and its projects as select options, [key, title] indented
export const projectOptions = repo =>
  [[repo, repo], ...projectTree(repo).map(t => [t.p.key, '\u2003'.repeat(t.d + 1) + t.p.title])]

// The project dialog: a new one in repo under parent, or project's; the project or nothing
export const editProject = props => openDialog(ProjectDialog, props)
// A repo's projects, like its labels
export const editProjects = repo => openDialog(ProjectsDialog, {repo})
// Create (no key), change or delete (no fields) a project of repo; the list is fresh when it returns
export async function saveProject(repo, key, fields) {
  const r = await api('/_issues/projects' + (key ? '/' + encodeURIComponent(key) : '') + '?repo=' +
    encodeURIComponent(repo), key ? fields ? 'PATCH' : 'DELETE' : 'POST', key ? fields : {project: fields})
  if (!r.error) await loadProjects()
  return r
}

// A repo's labels, fetched on first use and again on issues events
function loadLabels(repo) {
  return api('/_issues/labels?repo=' + encodeURIComponent(repo)).then(r => r.labels && (labelDefs[repo] = r.labels))
}
const asked = new Set()
export function labelsOf(repo) {
  if (!asked.has(repo)) {asked.add(repo); loadLabels(repo)}
  return labelDefs[repo] || []
}
export const labelOf = (repo, name) => labelsOf(repo).find(l => l.name === name) || {name, color: 'ededed'}
// A label's chip colors: its own, with black or white text, whichever reads better
export function chipStyle(l) {
  const c = (l.color || 'ededed').replace(/^#/, ''), [r, g, b] = [0, 2, 4].map(k => parseInt(c.slice(k, k + 2), 16))
  return {background: '#' + c, color: .299 * r + .587 * g + .114 * b > 150 ? '#000' : '#fff'}
}
// Make or change label name ({name, color, description}, a new name renames it on
// the issues) or delete it (no fields); the repo's labels are fresh when it returns
export async function saveLabel(repo, name, fields) {
  const r = await api(`/_issues/labels/${encodeURIComponent(repo)}/${encodeURIComponent(name)}`,
    fields ? 'PUT' : 'DELETE', fields)
  if (r.labels) labelDefs[repo] = r.labels
  return r
}
export const editLabels = repo => openDialog(LabelsDialog, {repo})

// A repo's issues as one file (jmpdsk issue export), downloaded
export async function exportIssues(repo) {
  const r = await api('/_issues/export?' + new URLSearchParams({repo}))
  if (r.error) return fail(r.error)
  const a = Object.assign(document.createElement('a'), {download: repo + '-issues.json',
    href: URL.createObjectURL(new Blob([JSON.stringify(r)], {type: 'application/json'}))})
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 1e4)
}
// A file of exportIssues, picked, into repo, which has no issues
export async function importIssues(repo) {
  const f = await new Promise(resolve => Object.assign(document.createElement('input'), {type: 'file',
    accept: '.json,application/json', onchange: e => resolve(e.target.files[0]), oncancel: () => resolve()}).click())
  if (!f) return
  const r = await api('/_issues/import?' + new URLSearchParams({repo}), 'POST', f)
  if (r.error) return fail(r.error)
  tell(`Imported ${r.issues} issues into ${repo}.` + (r.dropped.length ?
    '\nLinks to issues not in the file, dropped:\n' + r.dropped.join('\n') : ''))
}

// An issue's state as the .st badge shows it, as GitHub's: open, closed
// (completed) or its other reason (not planned, duplicate)
export const RESOLUTIONS = ['completed', 'not planned', 'duplicate']
export const stateClass = i => i.state === 'open' ? 'open' : i.resolution === 'completed' ? 'completed' : 'dropped'
export const stateText = i => i.state === 'closed' && i.resolution !== 'completed' && i.resolution || i.state
// An open issue's work status (derived by the server) as the .wk badge shows it, else nothing
export const workText = i => i.state === 'open' && {doing: 'in progress', review: 'review'}[i.status]
// An author is the owner or, by any other name, an agent
export const who = a => a === 'owner' ? 'owner' : 'agent'

// What waits on the owner: issues ready for review, open questions, open decisions
export const waitingOn = computed(() => ({
  review: active.value.filter(i => i.status === 'review'),
  questions: active.value.filter(i => i.questions),
  decisions: active.value.filter(i => i.labels.includes('decision') && i.status !== 'review' && !i.questions),
}))
// How many things in l wait on the owner: issues ready for review and open questions
export const waits = l => l.reduce((n, i) => n + (i.status === 'review') + i.questions, 0)
export const waitCount = computed(() => waits(active.value))

// A new issue's page (IssueView's draft), in project if given: its tab if open, else a new tab
export function newIssue(project = '') {
  const f = tabOf('issue-new:' + project)
  f ? select(...f) : addTab(layout.active, 'issue-new:' + project)
}
// The new issue's page done: it shows the issue created, ref, else closes.  Alone
// in its browser tab, it shows the issue there.
export function draftDone(project, ref) {
  if (location.hash.startsWith('#view=')) {
    if (!ref) return window.close()
    location.hash = '#view=' + encodeURIComponent('issue:' + ref)
    return location.reload()
  }
  const [gi, t] = tabOf('issue-new:' + project)
  ref ? t.item = 'issue:' + ref : closeTab(gi, t)
}

// An FTS5 prefix query for what was typed: each word quoted, so any text is valid
export const ftsQuery = t => t.trim().split(/\s+/).filter(Boolean)
  .map(w => `"${w.replace(/"/g, '""')}"*`).join(' ')

// The # search in the prompt box: issues matching word, repo's first
export const search = (word, repo) => list(word ? {q: ftsQuery(word), state: 'all'} : {})
  .then(r => (r.issues || []).sort((a, b) => (b.repo === repo) - (a.repo === repo)).slice(0, 12))
