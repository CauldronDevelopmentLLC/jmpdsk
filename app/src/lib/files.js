// Repo files: each repo's list (/_files), fetched on first use and kept; a
// file is at /<repo>/<path>.  File refs in text (repo/path:10-20) and tab
// items: "file:<repo>/<path>" with #L10 or #L10-L20, or a page's #anchor;
// folders "dir:<repo>/<path>".  For a file outside the repos, repo is OUTSIDE
// and path the absolute one without its first /.
import {computed, reactive, shallowReactive} from 'vue'
import {memo} from './format.js'
import {workspace} from './store.js'
import {layout, openItem} from './layout.js'
import {openDialog, unsavedAsk} from './dialog.js'
import RepoDialog from '../components/RepoDialog.vue'
import RemoveRepoDialog from '../components/RemoveRepoDialog.vue'
import OpenFileDialog from '../components/OpenFileDialog.vue'

export const OUTSIDE = '_f'

export const repoKeys = computed(() => (workspace.value.repos || []).map(r => r.key))
export const lists = shallowReactive({})  // by repo: {files, all, truncated}
const pending = {}  // by repo: its fetch

// Files with unsaved edits (EditView.vue): url to its save.  Leaving the page asks first.
export const unsaved = reactive(new Map())
addEventListener('beforeunload', e => unsaved.size && e.preventDefault())

// Before leaving url's editor: asks resume, discard or save if unsaved.  True to go on.
export async function leave(url) {
  const a = unsaved.has(url) && await unsavedAsk()
  if (a === true) await unsaved.get(url)()
  return a !== undefined && (a === 'Discard' || !unsaved.has(url))
}

// Fetch repo's list: every file with the Files pane's "All files", else git's view
export function load(repo, all = layout.allFiles) {
  return pending[repo] = fetch('/_files?' + new URLSearchParams(all ? {repo, all: 1} : {repo}))
    .then(r => r.ok && r.json()).then(r => r?.files && (lists[repo] = r)).catch(() => {})
}
// Every repo's list, each fetched once
export const loadAll = () => Promise.all(repoKeys.value.map(k => pending[k] || load(k)))
export const refresh = () => Promise.all(repoKeys.value.map(k => load(k)))

// Add a folder beside the workspace file as a repo, change one or take one
// out; the workspace event brings the new list
export const addRepo = () => openDialog(RepoDialog)
export const editRepo = name => openDialog(RepoDialog, {repo: workspace.value.repos.find(r => r.key === name)})
export const removeRepo = name => openDialog(RemoveRepoDialog, {repo: name})

// Ask for a path, in a repo or not, and open the file in a tab
export async function openFile() {
  const url = await openDialog(OpenFileDialog)
  if (url) openItem(itemOfUrl(url))
}

// Loaded files by base name: [[repo, path]]
const byName = computed(() => {
  const m = new Map()
  for (const [repo, l] of Object.entries(lists)) for (const p of l.files) {
    const b = p.slice(p.lastIndexOf('/') + 1)
    m.get(b)?.push([repo, p]) ?? m.set(b, [[repo, p]])
  }
  return m
})

// The file p names, [repo, path]: after a repo's folder (repo/path, /repo/path,
// ~/projects/repo/path) a file of its list, else for an absolute or ~/ path the
// file outside the repos, else the one loaded file whose path ends in p; null
// when several do
export function fileOf(p) {
  loadAll()
  p = p.replace(/^\.\//, '')
  const tail = byName.value.get(p.slice(p.lastIndexOf('/') + 1)) || []
  const s = '/' + p, l = tail.filter(([r, f]) => s.endsWith(`/${r}/${f}`))
  if (l.length) return l[0]
  if (/^~?\//.test(p)) return outside(p)
  const m = tail.filter(([, f]) => s.endsWith('/' + f))
  if (m.length) return m.length === 1 ? m[0] : null
}
// Named like a file (an extension, in a folder) and not one of the server's URLs
function outside(p) {
  const abs = p.replace(/^~/, workspace.value.home)
  return /^\/[^/_][^/]*\/.*[^/]\.[a-z]\w*$/i.test(abs) && !repoKeys.value.includes(splitUrl(abs)[0]) ?
    [OUTSIDE, abs.slice(1)] : null
}
// A url /repo/path as [repo, path]
export const splitUrl = u => {
  const i = u.indexOf('/', 1)
  return [u.slice(1, i), u.slice(i + 1)]
}

// Lines [a, b] as a ref's ":10-20" and an item's "#L10-L20"
const span = (l, s = '') => l ? s + l[0] + (l[1] > l[0] ? '-' + s + l[1] : '') : ''
export const fileRef = (repo, path, l) => (repo === OUTSIDE ? '' : repo) + '/' + path + (l ? ':' + span(l) : '')
export const fileItem = (repo, path, l, hash = '') => `file:${repo}/${path}` + (l ? '#' + span(l, 'L') : hash)

// A file item: {repo, path, lines, hash, url}
export function parseItem(item) {
  const [p, hash = ''] = item.slice(5).split(/(?=#)/), [repo, path] = splitUrl('/' + p)
  const m = hash.match(/^#L(\d+)(?:-L(\d+))?$/)
  return {repo, path, hash: m ? '' : hash, lines: m && [+m[1], +(m[2] || m[1])],
    url: `/${repo}/${path}`.replace(/[^/]+/g, encodeURIComponent)}
}

// A folder item: "dir:<repo>/<path>", the repo's root "dir:<repo>"; parsed {repo, path}
export const dirItem = (repo, path) => 'dir:' + repo + (path ? '/' + path : '')
export const parseDir = item => {
  const [repo, ...p] = item.slice(4).split('/')
  return {repo, path: p.join('/')}
}

// A url path (/repo/path#anchor) of a file as a file item; else undefined
export function itemOfUrl(u) {
  const [p, hash = ''] = (u || '').split(/(?=#)/), [repo, path] = splitUrl(decodeURIComponent(p))
  if (repo === OUTSIDE || repoKeys.value.includes(repo)) return fileItem(repo, path, null, hash)
}

// A filter: what of a thing (itself) has every word of q, any case
export function wordMatch(q, what = s => s) {
  const ws = q.toLowerCase().split(/\s+/).filter(Boolean)
  return d => ws.every(w => what(d).toLowerCase().includes(w))
}

// The @ search: files whose repo/path has every word of q, repo's first, then
// those whose name matches, shorter first
export async function findFiles(q, repo) {
  await loadAll()
  const m = wordMatch(q), name = wordMatch(q, s => s.slice(s.lastIndexOf('/'))), out = []
  for (const [r, l] of Object.entries(lists)) for (const p of l.files) {
    const s = r + '/' + p
    if (m(s)) out.push({repo: r, path: p, rank: (r !== repo) * 2 + !name(s)})
  }
  return out.sort((a, b) => a.rank - b.rank || a.path.length - b.path.length).slice(0, 12)
}

// File paths in html (not in tags, pre or links), with :10-20 or #L10-L20
// lines or a page's #anchor, and links to them, become links that open the
// file's tab
const REF = String.raw`(?::(\d+)(?:-(\d+))?|#L(\d+)(?:-L(\d+))?|(#[\w-]+))?`
const RE = new RegExp(String.raw`<pre\b[\s\S]*?</pre>|<a\b([^>]*)>([\s\S]*?)</a>|<[^>]*>|(?<![\w/.~:-])([\w.~/-]*[\w-])` +
  REF + String.raw`(?![\w/-])`, 'g')
const HREF = new RegExp(String.raw`\bhref="([^"#:?]+)` + REF + '"')
export const linkFiles = memo(html => html.replace(RE, (m, attrs, text, ...t) => {
  const [p, a, b, la, lb, anchor = ''] = attrs === undefined ? t : attrs.match(HREF)?.slice(1) || []
  if (!p || !/[/.]/.test(p)) return m
  const f = fileOf(p), l = (a ?? la) && [+(a ?? la), +(b ?? lb ?? a ?? la)]
  return f ? `<a class="ag-ref" href="/#view=${encodeURIComponent(fileItem(...f, l, anchor))}" target="_blank">${text ?? m}</a>` : m
}), () => byName.value)
