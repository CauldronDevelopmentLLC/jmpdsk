// Server state: agents and docs pushed over SSE, remote turn state, a clock
import {computed, reactive, ref, shallowRef} from 'vue'
import {ago, summary} from './format.js'

export const state = shallowRef({sessions: [], archived: [], status: {}, modules: []})
export const runs = shallowRef({})        // remote turn state by session id
export const workspace = shallowRef({title: '', docs: []})
export const changed = shallowRef([])      // paths of the last file change
export const notes = reactive({})     // input notes and errors by session id
export const now = ref(Date.now() / 1000)  // ages and countdowns follow it
setInterval(() => now.value = Date.now() / 1000, 1000)

// Agent modules (Claude Code, ...): what each one can do, from the server
export const modules = computed(() => state.value.modules || [])
export const moduleOf = id => modules.value.find(m => m.id === id)
export const can = (module, action) => !!moduleOf(module)?.actions.includes(action)

// POST to the remote API; errors come back as {error}
export const post = (action, body) => fetch('/_remote/' + action, {method: 'POST', body: JSON.stringify(body)})
  .then(r => /json/.test(r.headers.get('Content-Type')) ? r.json() : {error: `${r.status} ${r.statusText}`})
  .catch(e => ({error: e.message}))

// Status lines from docs/status match agents by description
function statusFor(desc) {
  const d = (desc || '').toLowerCase(), all = state.value.status || {}
  if (d) for (const name in all) {
    const n = name.toLowerCase()
    if (n === d || d.includes(n) || n.includes(d)) return all[name]
  }
}

// Every tree item by id: sessions, their agents and timers, archived sessions
export const nodes = computed(() => {
  const m = new Map(), s = state.value
  const add = x => m.set(x.id, Object.assign(x, {status: statusFor(x.desc)}))
  for (const ss of s.sessions) {
    const desc = ss.title || ss.id.slice(0, 8)
    add({...ss, kind: 'session', desc, st: ss.stopped ? 'stopped' : ss.state, run: ss.state !== 'ended'})
    for (const a of ss.agents) add({...a, kind: 'agent', agent: true, session: desc,
      repo: ss.repo, cwd: ss.cwd, desc: a.desc || a.type || a.id, run: !a.finished && !a.stopped,
      st: a.stopped ? 'stopped' : a.finished ? 'finished' : 'running'})
    if (ss.timers?.length) m.set('timers:' + ss.id,
      {id: 'timers:' + ss.id, kind: 'timers', desc: `Timers (${ss.timers.length})`,
        session: desc, sid: ss.id, module: ss.module, timers: ss.timers})
  }
  for (const a of s.archived || []) add({...a, kind: 'archived', archived: true,
    desc: a.title || a.id.slice(0, 8), st: 'archived'})
  return m
})

export const timers = computed(() => state.value.sessions.flatMap(s =>
  (s.timers || []).map(t => ({...t, session: s.title || s.id.slice(0, 8)}))))

export const lastAction = x => x.tool ? summary(x.tool.name, x.tool.input) : ''
// A tool call still running: what the agent waits on, and for how long
export const busyText = x => x.busy && x.tool ? `Running ${x.tool.name} for ${ago(x.busy)}: ` +
  summary(x.tool.name, x.tool.input).replace(/^[^:]*:\s*/, '') : ''
export const hasAsk = id => !!Object.keys(runs.value[id]?.asks || {}).length

// Context window by model, as the statusLine reports it; 1M until it has
export const windowOf = x => state.value.windows?.[x.model] || 1e6
export const ctxPct = x => x.ctx ? Math.min(100, 100 * x.ctx / windowOf(x)) : 0

// Docs by url, for tab titles
export const docs = computed(() => new Map(workspace.value.docs
  .flatMap(p => p.docs.map(d => [d.url, {...d, project: p.project}]))))

// A tab's title and icon
export function itemInfo(item) {
  if (item.startsWith('doc:')) {
    const url = item.slice(4)
    return {icon: url.endsWith('.md') ? 'md' : 'doc', title: docs.value.get(url)?.title || url.split('/').pop()}
  }
  const x = nodes.value.get(item)
  return {icon: x?.kind === 'timers' ? 'timer' : 'agent',
    title: !x ? item.slice(0, 8) : x.kind === 'timers' ? `${x.session}: timers` : x.desc}
}

// A stream the server closed with a 401 (token replaced, cookie gone): reload,
// so the server's "not signed in" page shows instead of a stale app
const signedOut = es => es.onerror = () => es.readyState === EventSource.CLOSED &&
  fetch('/_workspace').then(r => r.status === 401 && location.reload())

let remoteEvents
function onAgents(s) {
  state.value = s
  if (s.remote && !remoteEvents) {
    remoteEvents = new EventSource('/_remote/events')
    remoteEvents.onmessage = e => runs.value = JSON.parse(e.data)
    signedOut(remoteEvents)
  }
}

const onWorkspace = w => {
  workspace.value = w
  if (w.title) document.title = w.title
}

export function connect() {
  const es = new EventSource('/_events?agents')
  es.addEventListener('agents', e => onAgents(JSON.parse(e.data)))
  es.addEventListener('workspace', e => onWorkspace(JSON.parse(e.data)))
  es.onmessage = e => changed.value = JSON.parse(e.data)
  signedOut(es)
  fetch('/_agents').then(r => r.json()).then(onAgents)
  fetch('/_workspace').then(r => r.ok && r.json()).then(w => w && onWorkspace(w))
}
