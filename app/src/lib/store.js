// Server state: agents and the workspace pushed over SSE, remote turn state, a clock
import {computed, reactive, ref, shallowRef, watch} from 'vue'
import {ago, base, summary} from './format.js'
import {openItem} from './layout.js'
import {onIssues, titles} from './issues.js'
import {parseItem} from './files.js'
import {viewerOf} from './viewers.js'
import {listed, stream, termInfo, watched, onTerminal} from './terminal.js'
import {fail, openDialog} from './dialog.js'
import NewSessionDialog from '../components/NewSessionDialog.vue'

export const state = shallowRef({sessions: [], archived: [], status: {}, agents: []})
export const runs = shallowRef({})        // remote turn state by session id
export const workspace = shallowRef({title: '', repos: []})
export const settings = shallowRef({macros: []})  // the app's, for every session
export const changed = shallowRef([])      // paths of the last file change
export const mapped = shallowRef([])  // the map's parts changed, by the last map event (GET /_map)
export const artifacts = shallowRef(null)  // what agents published; null until loaded
export const notes = reactive({})     // input notes and errors by session id
export const now = ref(Date.now() / 1000)  // ages and countdowns follow it
export const untrusted = ref(false)  // the page loaded, its requests fail: the certificate (CertBanner)
setInterval(() => now.value = Date.now() / 1000, 1000)

// Agents (Claude Code, ...): what each one can do, from the server
export const agents = computed(() => state.value.agents || [])
export const agentOf = id => agents.value.find(m => m.id === id)
export const can = (agent, action) => !!agentOf(agent)?.actions.includes(action)

// POST JSON, or a file as it is; errors come back as {error}
export const send = (url, body) => fetch(url, {method: 'POST', body: body instanceof Blob ? body : JSON.stringify(body)})
  .then(r => /json/.test(r.headers.get('Content-Type')) ? r.json() : {error: `${r.status} ${r.statusText}`})
  .catch(e => ({error: e.message}))
export const post = (action, body) => send('/_remote/' + action, body)  // the remote API
export const answer = body => send('/_approvals/answer', body)

// The new-session dialog, props prefilled; the new session opens in a tab.  Its id
export async function newSession(props) {
  const f = await openDialog(NewSessionDialog, props)
  if (!f) return
  const r = await post('new', f)
  if (r.error) return fail(r.error)
  openItem(r.id)
  return r.id
}

// Status lines from docs/status match agents by description
function statusFor(desc) {
  const d = (desc || '').toLowerCase(), all = state.value.status || {}
  if (d) for (const name in all) {
    const n = name.toLowerCase()
    if (n === d || d.includes(n) || n.includes(d)) return all[name]
  }
}

// Every tree item by id: sessions, their agents, timers and artifacts, archived sessions
export const nodes = computed(() => {
  const m = new Map(), s = state.value
  const add = x => m.set(x.id, Object.assign(x, {status: statusFor(x.desc)}))
  for (const ss of s.sessions) {
    const desc = ss.title || ss.id.slice(0, 8)
    add({...ss, kind: 'session', desc, st: ss.stopped ? 'stopped' : ss.state, run: ss.state !== 'ended'})
    for (const a of ss.agents) add({...a, kind: 'agent', session: desc, sid: ss.id,
      repo: ss.repo, cwd: ss.cwd, desc: a.desc || a.type || a.id, run: !a.finished && !a.stopped,
      st: a.stopped ? 'stopped' : a.finished ? 'finished' : 'running'})
    if (ss.timers?.length) m.set('timers:' + ss.id,
      {id: 'timers:' + ss.id, kind: 'timers', icon: 'timer', desc: `Timers (${ss.timers.length})`,
        session: desc, sid: ss.id, agent: ss.agent, timers: ss.timers})
  }
  for (const a of s.archived || []) add({...a, kind: 'archived', archived: true,
    desc: a.title || a.id.slice(0, 8), st: 'archived'})
  for (const a of artifacts.value || []) m.set('artifact:' + a.id, {id: 'artifact:' + a.id, kind: 'artifact',
    icon: a.kind === 'proxy' ? 'proxy' : 'artifact', desc: a.title, sid: a.session, url: a.url,
    target: a.kind === 'proxy' ? `127.0.0.1:${a.port}${a.path}` : a.path, archived: a.archived})
  return m
})

export const timers = computed(() => state.value.sessions.flatMap(s =>
  (s.timers || []).map(t => ({...t, session: s.title || s.id.slice(0, 8)}))))

export const lastAction = x => x.tool ? summary(x.tool.name, x.tool.input) : ''
// A tool call still running: what the agent waits on, and for how long
export const busyText = x => x.busy && x.tool ? `Running ${x.tool.name} for ${ago(x.busy)}: ` +
  summary(x.tool.name, x.tool.input).replace(/^[^:]*:\s*/, '') : ''

// What waits on the owner, oldest first: approvals, questions and prompts only
// a terminal can answer (no tool), with who asks and the tab to open
export const waiting = computed(() => state.value.sessions.flatMap(s => {
  const sd = nodes.value.get(s.id)?.desc
  const w = (a, who, target) => ({...a, who, target, sid: s.id, sd,
    text: a.tool ? summary(a.tool, a.input) : a.title})
  return [...(s.asks || []).map(a => w(a, sd, s.id)),
    ...s.agents.flatMap(g => (g.asks || []).map(a => w(a, nodes.value.get(g.id)?.desc, g.id)))]
}).sort((a, b) => a.time - b.time))
// Open the tab of what waits, w, with its ask in view (Transcript scrolls to it)
export const revealed = shallowRef(null)
export function openAsk(w) {
  openItem(w.target)
  revealed.value = {id: w.id}
}
// A tree row's: an agent's own, a session's and its agents'
export const waitsOf = x => waiting.value.filter(w => x.kind === 'session' ? w.sid === x.id : w.target === x.id)
// The browser tab while anything waits: a count and word before its title and
// a dot on its icon, over the page's own icon if it has one
export const pageTitle = t => (waiting.value.length ? `(${waiting.value.length}) Waiting · ` : '') + t
export function iconDot() {
  const src = document.querySelector('link[rel~=icon]')?.href
  const link = Object.assign(document.createElement('link'), {rel: 'icon'})
  watch(() => !!waiting.value.length, async on => {
    if (!on) return link.remove()
    const c = Object.assign(document.createElement('canvas'), {width: 32, height: 32}), g = c.getContext('2d')
    const img = src && Object.assign(new Image(), {src})
    if (img) try {await img.decode(); g.drawImage(img, 0, 0, 32, 32)} catch {}
    g.fillStyle = getComputedStyle(document.body).getPropertyValue('--w-warn')
    g.arc(...src ? [22, 10, 9] : [16, 16, 14], 0, 2 * Math.PI)
    g.fill()
    link.href = c.toDataURL()
    if (waiting.value.length) document.head.append(link)
  })
}

// Browser notifications of new asks while the page is hidden, once allowed
export const notifyState = ref(typeof Notification === 'undefined' ? 'denied' : Notification.permission)
export const enableNotify = () => Notification.requestPermission().then(p => notifyState.value = p)
export function notifyWaiting(open) {
  let seen  // none on the first load: those are not new
  watch(waiting, ws => {
    const fresh = seen ? ws.filter(w => !seen.has(w.id)) : []
    seen = new Set(ws.map(w => w.id))
    if (!document.hidden || notifyState.value !== 'granted') return
    for (const w of fresh) {
      const n = new Notification(`${w.who} waits on you`, {body: w.text, tag: w.id})
      n.onclick = () => {focus(); open(w); n.close()}
    }
  })
}

// Context window by model, as the statusLine reports it; 1M until it has
export const windowOf = x => state.value.windows?.[x.model] || 1e6
export const ctxPct = x => x.ctx ? Math.min(100, 100 * x.ctx / windowOf(x)) : 0

// A tab's title and icon
export function itemInfo(item) {
  if (item.startsWith('file:')) {
    const f = parseItem(item)
    return {icon: viewerOf(f.path).icon, title: base(f.path)}
  }
  if (item.startsWith('dir:')) return {icon: 'folder', title: base(item.slice(4))}
  if (item.startsWith('term:')) return termInfo(item.slice(5))
  if (item.startsWith('issues:')) return {icon: 'issues', title: 'Issues · ' + item.slice(7)}
  if (item === 'board' || item.startsWith('board:')) return {icon: 'board', title: ['Board', item.slice(6)].filter(Boolean).join(' · ')}
  if (item === 'map') return {icon: 'map', title: 'Map'}
  if (item.startsWith('issue-new:')) return {icon: 'issue', title: 'New issue'}
  if (item.startsWith('issue:')) return {icon: 'issue', title: [item.slice(6), titles[item.slice(6)]].join(' ')}
  const x = nodes.value.get(item)
  return {icon: x?.icon || 'agent',
    title: !x ? item.slice(0, 8) : x.kind === 'timers' ? `${x.session}: timers` : x.desc}
}

// A stream the server closed with a 401 (token replaced, cookie gone): reload,
// so the server's "not signed in" page shows instead of a stale app
const signedOut = es => es.onerror = () => es.readyState === EventSource.CLOSED &&
  fetch('/_workspace').then(r => r.status === 401 && location.reload())

const onAgents = s => state.value = s

const onWorkspace = w => workspace.value = w

// The window's one stream (docs in its frames use it too): agents, turn state,
// terminals.  main: the whole app, which shows the artifacts agents open (not
// a solo view).
export function connect(main = false) {
  const es = window.DOCS_EVENTS = new EventSource(`/_events?agents&stream=${stream}` + (main ? '&open' : ''))
  // The stream's own open event shares the name and has no data: a new
  // stream, which follows no terminal yet.  A reconnect (the server
  // restarted, the network dropped) loads what it missed.
  let opened = false
  es.addEventListener('open', e => {
    if (e.data) return main && openItem(JSON.parse(e.data), -1)
    watched()
    if (opened) load()
    opened = true
  })
  es.addEventListener('remote', e => runs.value = JSON.parse(e.data))
  es.addEventListener('terminal', e => onTerminal(JSON.parse(e.data)))
  es.addEventListener('agents', e => onAgents(JSON.parse(e.data)))
  es.addEventListener('workspace', e => onWorkspace(JSON.parse(e.data)))
  es.addEventListener('settings', e => settings.value = JSON.parse(e.data))
  es.addEventListener('artifacts', e => artifacts.value = JSON.parse(e.data))
  es.addEventListener('terminals', e => listed.value = JSON.parse(e.data))
  es.addEventListener('issues', e => onIssues(JSON.parse(e.data)))
  es.addEventListener('map', e => mapped.value = JSON.parse(e.data))
  es.onmessage = e => changed.value = JSON.parse(e.data)
  signedOut(es)
  load()
}

// The state the stream sends only on changes
function load() {
  fetch('/_agents').then(r => r.json()).then(onAgents)
  fetch('/_remote/runs').then(r => r.ok && r.json()).then(r => r && (runs.value = r))
  // A network error just after the page itself loaded: the browser let the
  // page through its certificate warning but not the app's requests
  fetch('/_workspace').then(r => r.ok && r.json()).then(w => w && onWorkspace(w))
    .catch(e => untrusted.value = e instanceof TypeError && location.protocol === 'https:')
  fetch('/_settings').then(r => r.ok && r.json()).then(s => s && (settings.value = s))
  fetch('/_artifacts').then(r => r.ok && r.json()).then(a => a && (artifacts.value = a))
  fetch('/_remote/terminal/list').then(r => r.ok && r.json()).then(l => l && (listed.value = l))
}
