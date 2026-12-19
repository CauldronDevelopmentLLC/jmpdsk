// Terminals: shells on the server in "term:<id>" tabs.  The window's /_events
// stream carries their output, each from a byte offset a watch asks for;
// input goes in order, one request at a time.  Output is kept in
// IndexedDB as append-only chunks (the last LINES lines) so a reload shows it
// again; the stream resumes where the stored output ends, from the start
// when it is of another run (a configured terminal restarted with jmpdsk).
// The server's list of terminals, also those in no tab here, comes with the
// app's events.
import {reactive, shallowRef, watch} from 'vue'
import {closeTab, layout, openItem, tabOf} from './layout.js'
import {post} from './store.js'
import {confirm, fail, openDialog} from './dialog.js'
import TermDialog from '../components/TermDialog.vue'

export const terms = reactive({})  // id -> {title, exit, gone}
export const listed = shallowRef([])  // the server's: [{id, name, title, cwd, exit, started, conf}]

// A terminal's name: the user's, else the shell's title, else "Terminal"
export const listing = id => listed.value.find(l => l.id === id)
export const ownName = id => listing(id)?.name || ''
export const shellTitle = id => terms[id]?.title || listing(id)?.title || 'Terminal'
export const termName = id => ownName(id) || shellTitle(id)

// A tab's title and icon: its name and how it ended
export function termInfo(id) {
  const t = terms[id] || {}
  return {icon: 'terminal', title: termName(id) + (t.gone ? ' (ended)' : t.exit != null ? ` (exit ${t.exit})` : '')}
}

// Name it on the server, for every window; "" goes back to the shell's title
export async function rename(id, name) {
  const r = await post('terminal/rename', {id, name})
  if (r.error) fail(r.error)
}

// Its name, folder and startup command, saved in the workspace
export const configure = id => openDialog(TermDialog, {id})

// Exited, or gone with the last server
export const ended = id => terms[id]?.gone || terms[id]?.exit != null ||
  listed.value.find(l => l.id === id)?.exit != null

// Close a terminal: its tab, whose closing ends it, else on the server.  A
// running shell asks first.
export async function closeTerm(id) {
  if (!ended(id) && !await confirm('Close terminal? Its shell is killed.', 'Close')) return
  const f = tabOf('term:' + id)
  if (f) closeTab(...f)
  else end(id)
}

export async function newTerminal() {
  const r = await post('terminal/new', {})
  if (r.error) return fail(r.error)
  openItem('term:' + r.id)
}

// Exited: a new shell in the last one's folder.  Gone (jmpdsk restarted): a
// new terminal in its tab.
export async function restart(id, cols, rows) {
  if (!terms[id]?.gone) {
    const r = await post('terminal/restart', {id, cols, rows})
    return r.error && fail(r.error)
  }
  const r = await post('terminal/new', {cols, rows})
  if (r.error) return fail(r.error)
  const f = tabOf('term:' + id)
  if (f) f[1].item = 'term:' + r.id
}

// Input in order: what comes while a request is out goes with the next one
const inputs = {}  // id -> {q: [[binary, data]], busy}
export async function input(id, data, binary = false) {
  const x = inputs[id] ??= {q: [], busy: false}, last = x.q.at(-1)
  if (last?.[0] === binary) last[1] += data
  else x.q.push([binary, data])
  if (x.busy) return
  x.busy = true
  while (x.q.length) {
    const [binary, data] = x.q.shift()
    await post('terminal/write', {id, data, binary})
  }
  x.busy = false
}

export const resize = (id, cols, rows) => post('terminal/resize', {id, cols, rows})

// The stream (store.js connects it): subscribers by id, each with what takes
// its output and what clears it for another run's.  Each is watched from the
// offset its stored output has, again when the stream reconnects; output it
// has is dropped.
const subs = new Map()
export const stream = Math.random().toString(36).slice(2)
let following = Promise.resolve()  // in order: a quick unwatch and watch must not cross
const follow = (id, h) => following = following.then(() => post('terminal/watch', {stream, id, at: h?.at, started: h?.run}))
export const watched = () => subs.forEach((s, id) => follow(id, stores[id]))  // a new stream
export function onTerminal(m) {
  const s = subs.get(m.id), h = stores[m.id]
  if (!s || !h) return
  if (!m.data) {
    if (m.started && m.started !== h.run) {
      if (h.run) {clear(h); s.reset()}  // another run: its output comes from 0
      h.run = m.started
    }
    return Object.assign(terms[m.id], {exit: m.exit ?? null, gone: !!m.gone})
  }
  const b = bytes(m.data), skip = Math.max(0, h.at - m.at)
  if (skip >= b.length) return
  s.out(b.subarray(skip))
  add(h, b.subarray(skip), m.at + skip)
}
function bytes(b64) {
  if (Uint8Array.fromBase64) return Uint8Array.fromBase64(b64)
  const s = atob(b64), b = new Uint8Array(s.length)
  for (let i = 0; i < s.length; i++) b[i] = s.charCodeAt(i)
  return b
}

// After history(id): out(bytes) takes the output, reset() clears it
export function subscribe(id, out, reset) {
  terms[id] ??= {title: '', exit: null, gone: false}
  subs.set(id, {out, reset})
  follow(id, stores[id])
}
export function unsubscribe(id) {
  subs.delete(id)
  follow(id)
}

// Stored output.  Chunks are written every FLUSH ms, at most CHUNK bytes
// each; the oldest go once the rest holds LINES lines (or MAX bytes).
const LINES = 100000, MAX = 64 << 20, CHUNK = 1 << 20, FLUSH = 250
let db
const open = () => db ??= new Promise((ok, no) => {
  const r = indexedDB.open('jmpdsk-terminals', 1)
  r.onupgradeneeded = () => r.result.createObjectStore('chunks', {keyPath: ['id', 'at']})
  r.onsuccess = () => ok(r.result)
  r.onerror = () => no(r.error)
})
const range = id => IDBKeyRange.bound([id, 0], [id, Infinity])
async function tx(f) {
  const t = (await open()).transaction('chunks', 'readwrite'), r = f(t.objectStore('chunks'))
  return new Promise((ok, no) => {t.oncomplete = () => ok(r?.result); t.onerror = () => no(t.error)})
}
function lines(b) {
  let n = 0
  for (let i = b.indexOf(10); i >= 0; i = b.indexOf(10, i + 1)) n++
  return n
}

// id -> {id, chunks: [{at, size, lines}], lines, size, at, run, todo: [chunk], done: promise}:
// at where the output ends, run the terminal's start time on its server
const stores = {}
function trim(h) {
  const gone = []
  while (h.chunks.length > 1 && (h.lines - h.chunks[0].lines >= LINES || h.size > MAX)) {
    const c = h.chunks.shift()
    h.lines -= c.lines
    h.size -= c.size
    gone.push(c.at)
  }
  return gone
}

// A terminal's stored output, as one array
export async function history(id) {
  const all = await tx(s => s.getAll(range(id))).catch(() => [])
  const last = all.at(-1), h = stores[id] = {id, chunks: all.map(c => ({at: c.at, size: c.data.length, lines: c.lines})),
    lines: 0, size: 0, at: last ? last.at + last.data.length : 0, run: last?.run, todo: [],
    done: Promise.resolve(), timer: null}
  for (const c of h.chunks) {h.lines += c.lines; h.size += c.size}
  const data = new Uint8Array(h.size)
  all.reduce((i, c) => (data.set(c.data, i), i + c.data.length), 0)
  return data
}

// Store more output, from offset at
function add(h, b, at) {
  const t = h.todo.at(-1)
  if (t && t.at + t.size === at && t.size + b.length <= CHUNK) {t.parts.push(b); t.size += b.length}
  else h.todo.push({at, parts: [b], size: b.length})
  h.at = at + b.length
  h.timer ??= setTimeout(() => flush(h), FLUSH)
}

// Drop the stored output
function clear(h) {
  clearTimeout(h.timer)
  Object.assign(h, {chunks: [], lines: 0, size: 0, at: 0, todo: [], timer: null})
  h.done = h.done.then(() => tx(s => s.delete(range(h.id)))).catch(() => {})
}

function flush(h) {
  h.timer = null
  const {id, run} = h, todo = h.todo.splice(0).map(t => {
    const data = new Uint8Array(t.size)
    t.parts.reduce((i, p) => (data.set(p, i), i + p.length), 0)
    return {id, at: t.at, data, lines: lines(data), run}
  })
  for (const c of todo) {
    h.chunks.push({at: c.at, size: c.data.length, lines: c.lines})
    h.lines += c.lines
    h.size += c.data.length
  }
  const gone = trim(h)
  h.done = h.done.then(() => tx(s => {
    for (const c of todo) s.put(c)
    for (const at of gone) s.delete([id, at])
  })).catch(() => {})
}

async function forget(id) {
  const h = stores[id]
  delete stores[id]
  if (h) {clearTimeout(h.timer); await h.done}
  await tx(s => s.delete(range(id))).catch(() => {})
}

function end(id) {
  post('terminal/close', {id})
  forget(id)
  delete terms[id]
}

// The terminals in tabs here
export const tabbed = () => layout.groups.flatMap(g => g.tabs.map(t => t.item))
  .filter(i => i?.startsWith('term:')).map(i => i.slice(5))

// A closed terminal tab ends its terminal and its stored output
export const watchClosed = () => watch(tabbed, (now, old) => old.filter(i => !now.includes(i)).forEach(end))

// xterm's colors from the app's: background, ink and the palette's hues
export function theme() {
  const s = getComputedStyle(document.body), v = n => s.getPropertyValue('--w-' + n).trim()
  const dark = matchMedia('(prefers-color-scheme: dark)').matches && document.documentElement.dataset.theme !== 'light'
  const c = {red: v('sbx'), green: v('ok'), yellow: v('warn'), blue: v('saas'), magenta: v('worker'), cyan: v('cbang')}
  const bright = Object.fromEntries(Object.entries(c).map(([k, x]) => ['bright' + k[0].toUpperCase() + k.slice(1), x]))
  return {...c, ...bright, background: v('surface'), foreground: v('ink'), cursor: v('ink'),
    cursorAccent: v('surface'), selectionBackground: v('saas') + '55',
    black: dark ? v('rule') : v('ink'), brightBlack: v('muted'),
    white: dark ? v('ink') : v('muted'), brightWhite: dark ? v('ink') : v('rule')}
}
