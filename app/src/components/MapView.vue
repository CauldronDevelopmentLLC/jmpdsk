<!-- The project map (JD-62): every repo's files from /_map, laid out by
     lib/maplayout.js and drawn on a canvas.  Wheel, drag and keys zoom and
     pan; labels show as they fit: repos and top folders far out, files
     closer.  The views change only color, outline and edges over the same
     base.  A click on a file pins its card, every entry a link (Ctrl+click:
     a browser tab); a double-click opens the file or folder; a click on a
     folder zooms into it; Esc or a click on empty map unpins.  Right-click
     a file or folder for its menu: open it, hide it, or its group.
     Shift+drag selects siblings of one folder to hide or group.  The Hidden
     menu shows them again.  Groups and hidden paths are the workspace's
     (POST /_map/groups). -->
<script setup>
import {computed, onBeforeUnmount, onMounted, ref, shallowRef, watch} from 'vue'
import {at as nodeAt, band, tree, layout as place} from '../lib/maplayout.js'
import {ask, fail} from '../lib/dialog.js'
import {layout, openItem, popOut} from '../lib/layout.js'
import {ago} from '../lib/format.js'
import {changes} from '../lib/issues.js'
import {mapped, state} from '../lib/store.js'
import Icon from './Icon.vue'
import ContextMenu from './ContextMenu.vue'

const VIEWS = {size: 'Size', churn: 'Churn', deps: 'Dependencies', coupling: 'Coupling', shared: 'Shared',
  issues: 'Issues', agents: 'Agents'}
const DAYS = [[30, '30 days'], [90, '90 days'], [365, 'A year']]
const W = 1600, H = 1000  // the world the layout fills; the view scales it
const MIN = 3, OPEN = 200  // px: a smaller folder is one block; edges bundle at a folder narrower than OPEN
const BIG = 500           // lines: a longer file stands out
const CLASS = {code: 'saas', test: 'cbang', doc: 'worker', config: 'store', data: 'ext', generated: 'ext', asset: 'ext'}
// Issue states as the board shows them, most pressing first: [color, fill, line width]
const STATES = {doing: ['warn', .3, 2.5], blocked: ['sbx', 0, 2], review: ['worker', .2, 1.5], todo: ['ink', 0, 1.5],
  done: ['ok', .45, 1]}
const NAMES = {doing: 'in progress', blocked: 'blocked', review: 'review', todo: 'to do', done: 'done'}
const LEGEND = {
  size: [['saas', 'code'], ['cbang', 'test'], ['worker', 'doc'], ['store', 'config'], ['ext', 'data'],
    ['app', `${BIG}+ lines`, 1], ['sbx', `${2 * BIG}+ lines`, 1]],
  churn: [['app', 'commits in the window']], deps: [['ink', 'imports'], ['sbx', 'folder cycle']],
  coupling: [['worker', 'change together'], ['muted', 'with tests']], shared: [['saas', 'imported by many']],
  issues: Object.entries(NAMES).map(([s, t]) => [STATES[s][0], t, STATES[s][1] ? 0 : 1]),
  agents: [['saas', 'edited by a live agent'], ['ext', 'by an ended session']]}

layout.map ??= {view: 'size', days: 90}
const view = computed(() => layout.map.view)
const el = ref(), cv = ref(), data = shallowRef(null), agents = shallowRef([]), err = ref('')
const hov = shallowRef(null), pin = shallowRef(null), at = ref([0, 0])
const ctxMenu = shallowRef(null)  // {x, y, items, sel?}

// GET /_map ("map"), or a part of it; the last request of each wins
const seqs = {}
async function get(part) {
  const s = seqs[part] = (seqs[part] || 0) + 1
  const r = await fetch(part === 'map' ? '/_map?days=' + layout.map.days : '/_map?part=' + part)
    .then(r => r.ok && /json/.test(r.headers.get('Content-Type')) ? r.json()
      : {error: `Map: ${r.status} ${r.statusText}`})
    .catch(e => ({error: e.message}))
  if (s !== seqs[part]) return
  err.value = r.error || ''
  if (r.error) return
  if (part === 'map') data.value = r
  else if (part === 'groups') data.value &&= {...data.value, ...r}
  if (r.agents) agents.value = r.agents
}
const load = () => get('map')
watch(() => layout.map.days, load, {immediate: true})
// Live, at most once a second each, so a burst is one load: the whole map
// when the server says files or HEAD changed and on issue changes; only the
// agents when they touch files or start or stop working; the groups when
// saved
const soon = {}
const later = part => soon[part] ??= setTimeout(() => {soon[part] = null; get(part)}, 1000)
const working = computed(() => state.value.sessions.filter(s => s.state === 'working').map(s => s.id).join())
watch(changes, () => later('map'))
watch(mapped, ps => ps.forEach(later))
watch(working, () => later('agents'))

const push = (m, k, v) => m.get(k)?.push(v) ?? m.set(k, [v])
const log = (v, max) => Math.min(1, Math.log1p(v) / Math.log1p(max || 1))
const dir = p => p.slice(0, Math.max(0, p.lastIndexOf('/')))
const under = (p, q) => p === q || p.startsWith(q + '/')

// The base (tree and rectangles) and what each view looks up, per load
const M = computed(() => {
  const d = data.value
  if (!d) return
  const bulk = new Set(d.bulk), root = tree(d.files, bulk, d.groups, d.hidden), rects = place(root, W, H)
  const nodes = new Map(), walk = n => {
    nodes.set(n.path, n)
    n.kids?.forEach(walk)
  }
  walk(root)
  const issues = new Map(), docs = new Map(), fanin = new Map(), cyc = new Map()
  for (const i of d.issues) for (const p of i.files) push(issues, p, i)
  for (const x of d.docs) for (const p of x.files) push(docs, p, x.doc)
  for (const e of d.deps) fanin.set(e.to, (fanin.get(e.to) || 0) + 1)
  d.cycles.forEach((c, i) => c.forEach(f => cyc.set(f, i)))
  const cls = p => nodes.get(p)?.file?.class, ci = p => cyc.get(dir(p))
  const max = {churn: Math.max(0, ...d.files.map(f => f.churn?.commits || 0)), fanin: Math.max(0, ...fanin.values()),
    lines: Math.max(0, ...d.files.filter(f => !bulk.has(f.class)).map(f => f.lines))}
  // Edges: [a, b, highlighted] (a folder cycle; coupling not with a test)
  const edges = {deps: d.deps.map(e => [e.from, e.to, ci(e.from) !== undefined && ci(e.from) === ci(e.to) &&
      dir(e.from) !== dir(e.to)]),
    coupling: d.coupling.map(c => [c.a, c.b, (cls(c.a) === 'test') === (cls(c.b) === 'test')])}
  return {bulk, root, rects, nodes, issues, docs, fanin, cyc, max, edges}
})
// Files agents read or edited: path -> [{...agent, at: {read, edit}}];
// apart, as they change often
const touched = computed(() => {
  const m = new Map()
  for (const a of agents.value) for (const p in a.files) push(m, p, {...a, at: a.files[p]})
  return m
})

// Token colors as [r, g, b], read from the page (they follow the theme)
let C = {}
const mix = (a, b, t) => `rgb(${a.map((x, i) => Math.round(x + (b[i] - x) * t))})`
function colors() {
  const p = el.value.appendChild(document.createElement('i'))
  for (const k of ['surface', 'sunk', 'ink', 'muted', 'rule', 'saas', 'app', 'worker', 'cbang', 'store', 'ext', 'sbx',
    'ok', 'warn']) {
    p.style.color = `var(--w-${k})`
    C[k] = getComputedStyle(p).color.match(/[\d.]+/g).slice(0, 3).map(Number)
  }
  p.remove()
  C.css = Object.fromEntries(Object.entries(C).map(([k, v]) => [k, `rgb(${v})`]))
}

// A file's look in the view: [fill, outline color or null, line width]
function look(n) {
  const f = n.file, p = n.path, m = M.value, S = C.surface, c = C[CLASS[f.class] || 'ext'], faint = mix(S, c, .07)
  switch (view.value) {
    case 'size': {
      const big = !m.bulk.has(f.class) && f.lines >= BIG
      return [mix(S, c, .1 + .4 * log(f.lines, m.max.lines)), big && C.css[f.lines >= 2 * BIG ? 'sbx' : 'app'],
        big ? (f.lines >= 2 * BIG ? 3 : 2) : 0]
    }
    case 'churn': {
      const k = f.churn?.commits
      return [k ? mix(S, C.app, .15 + .75 * log(k, m.max.churn)) : faint]
    }
    case 'shared': {
      const k = m.fanin.get(p)
      return [k ? mix(S, C.saas, .15 + .75 * log(k, m.max.fanin)) : faint]
    }
    case 'issues': {
      const l = m.issues.get(p)
      if (!l) return [faint]
      const s = Object.keys(STATES).find(s => l.some(i => i.status === s)) || 'todo', [k, t, w] = STATES[s]
      return [t ? mix(S, C[k], t) : C.css.sunk, C.css[k], w]
    }
    case 'agents': {
      const l = touched.value.get(p)
      if (!l) return [faint]
      const run = l.filter(a => a.run)
      return run.length ? [mix(S, C.saas, run.some(a => a.at.edit) ? .55 : .22), C.css.saas, 1.5]
        : [mix(S, C.ext, .25)]
    }
  }
  return [faint]
}

// The view: screen = world * s + (x, y), in CSS pixels
const v = {s: 1, x: 0, y: 0}
let cw = 0, ch = 0, ctx, frame, fitted = false
const draw = () => frame ??= requestAnimationFrame(paint)
const fit = () => {
  v.s = Math.min(cw / W, ch / H) * .96
  v.x = (cw - W * v.s) / 2
  v.y = (ch - H * v.s) / 2
  draw()
}
const box = b => [b.x * v.s + v.x, b.y * v.s + v.y, b.w * v.s, b.h * v.s]

// Text cut to w pixels with an ellipsis
function cut(t, w) {
  if (ctx.measureText(t).width <= w) return t
  let lo = 0, hi = t.length
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1
    if (ctx.measureText(t.slice(0, mid) + '…').width <= w) lo = mid
    else hi = mid - 1
  }
  return lo ? t.slice(0, lo) + '…' : ''
}
const font = (px, bold) => ctx.font = `${bold ? 600 : 400} ${px}px system-ui, sans-serif`

function paint() {
  frame = null
  const m = M.value
  ctx.setTransform(devicePixelRatio, 0, 0, devicePixelRatio, 0, 0)
  ctx.fillStyle = C.css.sunk
  ctx.fillRect(0, 0, cw, ch)
  if (!m) return
  const labels = []
  ctx.textBaseline = 'middle'
  const cell = n => {
    const b = m.rects.get(n.path), [x, y, w, h] = box(b)
    if (x > cw || y > ch || x + w < 0 || y + h < 0 || w < .3 || h < .3) return
    if (!n.kids) {  // a file
      const [fill, line, lw] = look(n)
      ctx.fillStyle = fill
      ctx.fillRect(x, y, w, h)
      if (w > 4 && h > 4) {
        ctx.strokeStyle = line || C.css.rule
        ctx.lineWidth = line ? Math.min(lw, w / 4, h / 4) : 1
        const i = line ? ctx.lineWidth / 2 : .5
        ctx.strokeRect(x + i, y + i, w - 2 * i, h - 2 * i)
      }
      if (w > 8 && touched.value.get(n.path)?.some(a => a.run)) {
        ctx.fillStyle = C.css.saas
        ctx.beginPath()
        ctx.arc(x + w - 4, y + 4, Math.min(3, w / 6), 0, 7)
        ctx.fill()
      }
      if (w >= 36 && h >= 12) {
        const px = Math.min(12, h * .55)
        font(px)
        ctx.fillStyle = C.css.ink
        const ty = h >= 32 ? y + 4 + px / 2 : y + h / 2
        ctx.fillText(cut(n.name, w - 8), x + 4, ty)
        if (h >= 32) {
          ctx.fillStyle = C.css.muted
          ctx.fillText(cut(`${n.file.lines} lines`, w - 8), x + 4, ty + px * 1.3)
        }
      }
      return
    }
    ctx.fillStyle = mix(C.surface, C.sunk, b.depth % 2 ? .45 : 0)
    ctx.fillRect(x, y, w, h)
    const cy = view.value === 'deps' && m.cyc.has(n.path)
    if (w > 4) {
      ctx.strokeStyle = cy ? C.css.sbx : b.depth < 2 ? C.css.muted : C.css.rule
      ctx.lineWidth = cy ? 2 : 1
      ctx.strokeRect(x + .5, y + .5, w - 1, h - 1)
    }
    if (w < MIN || h < MIN) return
    n.kids.forEach(cell)
    const hh = (b.head || 0) * v.s
    if (hh >= 9 && w >= 30) labels.push([n, x, y, w, hh])
  }
  cell(m.root)
  edges(m)
  // Folder labels in their band, over the edges: repos and top folders far out, deeper ones closer
  ctx.fillStyle = C.css.ink
  for (const [n, x, y, w, h] of labels) {
    font(Math.min(h * .7, 16), true)
    ctx.fillText(cut(n.name, w - 8), x + 4, y + h / 2)
  }
  // The hovered node, the selected siblings, the band
  const ring = (p, c) => {
    const b = m.rects.get(p)
    if (!b) return
    const [x, y, w, h] = box(b)
    ctx.strokeStyle = c
    ctx.lineWidth = 2
    ctx.strokeRect(x + 1, y + 1, w - 2, h - 2)
  }
  if (hov.value) ring(hov.value.path, C.css.ink)
  for (const k of (drag?.sel || ctxMenu.value?.sel)?.kids || []) ring(k.path, C.css.saas)
  if (drag?.band && drag.moved) {
    ctx.setLineDash([4, 3])
    ctx.strokeStyle = C.css.saas
    ctx.lineWidth = 1
    ctx.strokeRect(...rect(drag.band, drag.p))
    ctx.setLineDash([])
  }
}

// The deepest drawn node over path p, none if hidden: edges bundle at a
// folder until it opens
function rep(m, p) {
  if (!m.nodes.has(p)) return
  let q = '', r
  for (const s of p.split('/')) {
    q = q ? q + '/' + s : s
    const b = m.rects.get(q)
    if (!b) return r
    r = q
    if (b.w * v.s < OPEN) break
  }
  return r
}

// Dependency or coupling edges between the drawn nodes, wider for more; a
// hovered node's edges stand out.  Imports end in a dot at the imported side.
function edges(m) {
  const l = m.edges[view.value]
  if (!l) return
  const agg = new Map(), h = hov.value?.path
  for (const [a, b, hi] of l) {
    const ra = rep(m, a), rb = rep(m, b)
    if (!ra || !rb || ra === rb) continue
    const k = ra + '\n' + rb, e = agg.get(k) || agg.set(k, {a: ra, b: rb, n: 0, hi: false}).get(k)
    e.n++
    e.hi ||= hi
  }
  const deps = view.value === 'deps', on = p => h !== undefined && (under(p, h) || under(h, p))
  for (const e of agg.values()) {
    const [ax, ay, aw, ah] = box(m.rects.get(e.a)), [bx, by, bw, bh] = box(m.rects.get(e.b))
    const x0 = ax + aw / 2, y0 = ay + ah / 2, x1 = bx + bw / 2, y1 = by + bh / 2
    const touch = on(e.a) || on(e.b)
    ctx.globalAlpha = h !== undefined ? (touch ? 1 : .08) : e.hi ? .85 : .4
    ctx.strokeStyle = ctx.fillStyle = C.css[deps ? (e.hi ? 'sbx' : 'ink') : e.hi ? 'worker' : 'muted']
    ctx.lineWidth = Math.min(8, 1 + Math.log2(e.n))
    ctx.beginPath()
    ctx.moveTo(x0, y0)
    ctx.quadraticCurveTo((x0 + x1) / 2 - (y1 - y0) * .2, (y0 + y1) / 2 + (x1 - x0) * .2, x1, y1)
    ctx.stroke()
    if (deps) {
      ctx.beginPath()
      ctx.arc(x1, y1, ctx.lineWidth + 1.5, 0, 7)
      ctx.fill()
    }
  }
  ctx.globalAlpha = 1
}

// The node at screen point (x, y)
const hit = (x, y) => M.value && nodeAt(M.value.root, M.value.rects, (x - v.x) / v.s, (y - v.y) / v.s)

// Zoom by f about screen point (x, y)
function zoom(f, x = cw / 2, y = ch / 2) {
  const fit = Math.min(cw / W, ch / H), s = Math.min(fit * 5000, Math.max(fit * .5, v.s * f))
  v.x = x - (x - v.x) * s / v.s
  v.y = y - (y - v.y) * s / v.s
  v.s = s
  draw()
}
// Glide to show world box b
let glide
function flyTo(b) {
  const s1 = Math.min(cw / b.w, ch / b.h) * .92, s0 = v.s, t0 = performance.now()
  const c0 = [(cw / 2 - v.x) / v.s, (ch / 2 - v.y) / v.s], c1 = [b.x + b.w / 2, b.y + b.h / 2]
  cancelAnimationFrame(glide)
  const step = t => {
    const k = Math.min(1, (t - t0) / 300), e = k * (2 - k)
    v.s = s0 * (s1 / s0) ** e
    v.x = cw / 2 - (c0[0] + (c1[0] - c0[0]) * e) * v.s
    v.y = ch / 2 - (c0[1] + (c1[1] - c0[1]) * e) * v.s
    paint()
    if (k < 1) glide = requestAnimationFrame(step)
  }
  glide = requestAnimationFrame(step)
}

// Open item in a tab; with Ctrl, or in a view of one item, in a browser tab
function open(e, item) {
  if (e?.ctrlKey || e?.metaKey || location.hash.startsWith('#view=')) popOut(item)
  else openItem(item)
}

// Groups and hidden paths: save them all; every map shows them
async function save(groups, hidden = data.value.hidden) {
  const r = await fetch('/_map/groups', {method: 'POST', body: JSON.stringify({groups, hidden})})
    .then(r => r.ok ? r.json() : {error: `Saving the groups: ${r.status} ${r.statusText}`})
    .catch(e => ({error: e.message}))
  if (r.error) return fail(r.error)
  data.value = {...data.value, ...r}
}
const groups = () => data.value.groups
const setGroup = (g, to) => save(groups().flatMap(x => x !== g ? [x] : to ? [{...g, ...to}] : []))
const hide = ps => save(groups(), [...data.value.hidden, ...ps])
const show = p => save(groups(), data.value.hidden.filter(x => x !== p))
// Name a group of folder d, not taken by another there
async function named(text, d, g) {
  const name = await ask(text, g?.name || '', g ? 'Rename' : 'Group')
  if (name && groups().some(x => x !== g && x.dir === d && x.name === name))
    return fail(`${d || 'The workspace'} has a group ${name} already.`)
  return name
}
// Group siblings s (band()); they leave other groups
async function group(s) {
  const d = s.dir.path, name = await named(`Group ${s.kids.length} in ${d || 'the workspace'} as`, d)
  if (!name) return
  const kids = s.kids.map(k => k.name)
  save([...groups().flatMap(g => {
    const ks = g.dir === d ? g.kids.filter(k => !kids.includes(k)) : g.kids
    return ks.length ? [{...g, kids: ks}] : []
  }), {dir: d, name, kids}])
}
const rename = async g => {
  const name = await named('Rename the group', g.dir, g)
  if (name) setGroup(g, {name})
}
// The group n is in
const groupOf = n => groups().find(g => g.dir === dir(n.path) && g.kids.includes(n.name))
const groupName = g => (g.dir ? g.dir + '/' : '') + g.name

// A file's or folder's item
const itemOf = n => (n.file ? 'file:' : 'dir:') + n.path

// Menus: a node's, a selection's (sel, from band()), the hidden ones'
function nodeItems(n) {
  const g = groupOf(n)
  return [['popout', 'Open', () => open(null, itemOf(n))],
    ['hide', 'Hide', () => hide([n.path])],
    ...g ? [['hide', `Hide group ${g.name}`, () => setGroup(g, {hidden: true})],
      ['edit', `Rename group ${g.name}…`, () => rename(g)], ['x', `Ungroup ${g.name}`, () => setGroup(g)]] : []]
}
const selItems = s => [['hide', `Hide ${s.kids.length}`, () => hide(s.kids.map(k => k.path))],
  ['newProject', 'Group…', () => group(s)]]
const hidden = computed(() => data.value ? [
  ...data.value.hidden.map(p => ['show', p, () => show(p)]),
  ...groups().filter(g => g.hidden).map(g => ['show', groupName(g) + ' (group)',
    () => setGroup(g, {hidden: false})])] : [])
const showAll = () => save(groups().map(g => ({...g, hidden: false})), [])
function hiddenMenu(e) {
  const r = e.currentTarget.getBoundingClientRect()
  ctxMenu.value = {x: r.left, y: r.bottom + 2,
    items: [...hidden.value, ...hidden.value.length > 1 ? [['show', 'Show all', showAll]] : []]}
}

const pos = e => {
  const r = cv.value.getBoundingClientRect()
  return [e.clientX - r.left, e.clientY - r.top]
}
// The screen box [x, y, w, h] with corners a and b
const rect = (a, b) => [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.abs(a[0] - b[0]), Math.abs(a[1] - b[1])]
// drag: {p, moved}; with Shift also band, its start, and sel, what it selects
let drag
let last = {}  // the last click: {n, p, t}; a second one soon after at p is a double-click's
function down(e) {
  if (e.button) return
  cv.value.setPointerCapture(e.pointerId)
  drag = {p: pos(e), moved: false, band: e.shiftKey && pos(e)}
}
function move(e) {
  const p = pos(e)
  at.value = p
  if (drag) {
    const dx = p[0] - drag.p[0], dy = p[1] - drag.p[1]
    if (!drag.moved && Math.hypot(dx, dy) < 4) return
    drag.moved = true
    hov.value = null
    drag.p = p
    if (drag.band) {
      const [x, y, w, h] = rect(drag.band, p), m = M.value
      drag.sel = m && band(m.root, m.rects, {x: (x - v.x) / v.s, y: (y - v.y) / v.s, w: w / v.s, h: h / v.s})
    } else {
      v.x += dx
      v.y += dy
    }
    return draw()
  }
  const n = hit(...p)
  if (n !== hov.value) {
    hov.value = n
    draw()
  }
}
// A click pins a file's or cell's card, Ctrl+click opens the file in a
// browser tab; a click on a folder zooms into it
function up(e) {
  const d = drag
  drag = null
  if (!d) return
  if (d.band && d.moved) {
    if (d.sel?.kids.length) ctxMenu.value = {x: e.clientX, y: e.clientY, items: selItems(d.sel), sel: d.sel}
    return draw()
  }
  if (d.moved) return
  const p = pos(e), n = hit(...p)
  pin.value = null
  if (e.timeStamp - last.t < 500 && Math.hypot(p[0] - last.p[0], p[1] - last.p[1]) < 4) return  // for dbl()
  last = {n, p, t: e.timeStamp}
  if (!n) return
  if (n.kids) return flyTo(M.value.rects.get(n.path))
  if (n.file && (e.ctrlKey || e.metaKey)) return open(e, 'file:' + n.path)
  pin.value = {n, at: pos(e)}
}
// A double-click opens the first click's file or folder (a folder's zoom moved the map)
function dbl(e) {
  const {n} = last
  pin.value = null
  last = {}
  if (n?.path) open(e, itemOf(n))
}
function menu(e) {
  const n = hit(...pos(e))
  pin.value = null
  if (n?.path) ctxMenu.value = {x: e.clientX, y: e.clientY, items: nodeItems(n)}
}
function leave() {
  hov.value = null
  draw()
}
function wheel(e) {
  if (e.ctrlKey) return  // the tab's zoom (lib/zoom.js)
  e.preventDefault()
  zoom(Math.exp(-e.deltaY * (e.deltaMode ? 40 : 1) * .0015), ...pos(e))
}
const PAN = {ArrowLeft: [1, 0], ArrowRight: [-1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1]}
function key(e) {
  if (e.ctrlKey || e.metaKey || e.altKey) return
  const k = e.key, views = Object.keys(VIEWS)
  if (k === '+' || k === '=') zoom(1.5)
  else if (k === '-' || k === '_') zoom(1 / 1.5)
  else if (k === '0' || k === 'Home') fit()
  else if (PAN[k]) {
    v.x += PAN[k][0] * cw / 6
    v.y += PAN[k][1] * ch / 6
    draw()
  } else if (k === 'Escape') pin.value = null
  else if (k >= '1' && k <= String(views.length)) layout.map.view = views[k - 1]
  else return
  e.preventDefault()
}

// The card: the pinned node's, else the hovered node's
const card = computed(() => {
  const n = pin.value?.n || hov.value, m = M.value
  if (!n || !m || ctxMenu.value) return
  const p = n.path, g = groupOf(n), x = {path: p || 'Workspace', group: g && groupName(g)}
  if (n.kids) {
    const fs = [], all = k => k.file ? fs.push(k.file) : k.kids.forEach(all)
    all(n)
    return {...x, sub: `${fs.length} files · ${fs.reduce((s, f) => s + f.lines, 0)} lines`}
  }
  const f = n.file, c = f.churn, k = m.fanin.get(p)
  return {...x, file: true, sub: [`${f.lines} lines`, f.class, f.lang].filter(Boolean).join(' · '),
    churn: c && `${c.commits} commits, +${c.added} −${c.deleted}, last ${ago(c.last)} ago`,
    fanin: k && `Imported by ${k} file${k > 1 ? 's' : ''}`, issues: m.issues.get(p) || [], docs: m.docs.get(p) || [],
    agents: (touched.value.get(p) || []).map(a => ({...a,
      did: a.at.edit ? `edited ${ago(a.at.edit)} ago` : `read ${ago(a.at.read)} ago`}))}
})
const cardAt = computed(() => {
  const [x, y] = pin.value?.at || at.value
  return {[x > cw * .6 ? 'right' : 'left']: (x > cw * .6 ? cw - x : x) + 14 + 'px',
    [y > ch * .6 ? 'bottom' : 'top']: (y > ch * .6 ? ch - y : y) + 14 + 'px'}
})
// A card link: App.vue opens it in a tab (with Ctrl, the browser in a new one)
const link = item => ({href: '/#view=' + encodeURIComponent(item), target: '_blank', onClick: () => pin.value = null})

watch([M, touched, view, pin, ctxMenu], draw)
let ro, dark
onMounted(() => {
  ctx = cv.value.getContext('2d')
  colors()
  ro = new ResizeObserver(() => {
    const r = el.value.getBoundingClientRect()
    if (!r.width || !r.height) return
    // Keep the center in place
    v.x += (r.width - cw) / 2
    v.y += (r.height - ch) / 2
    cw = r.width
    ch = r.height
    cv.value.width = Math.round(cw * devicePixelRatio)
    cv.value.height = Math.round(ch * devicePixelRatio)
    if (!fitted) fit()
    fitted = true
    paint()
  })
  ro.observe(el.value)
  dark = matchMedia('(prefers-color-scheme: dark)')
  dark.onchange = () => {colors(); draw()}
})
onBeforeUnmount(() => {
  ro.disconnect()
  dark.onchange = null
  cancelAnimationFrame(frame)
  cancelAnimationFrame(glide)
  Object.values(soon).forEach(clearTimeout)
})
</script>

<template>
  <div class="map">
    <div class="bar">
      <b>Map</b>
      <select v-model="layout.map.view" title="What color, outlines and edges show (keys 1 to 7)">
        <option v-for="(t, k) in VIEWS" :key="k" :value="k">{{ t }}</option></select>
      <select v-if="view === 'churn' || view === 'coupling'" v-model="layout.map.days" title="History window">
        <option v-for="[d, t] in DAYS" :key="d" :value="d">{{ t }}</option></select>
      <span class="legend"><span v-for="[c, t, line] in LEGEND[view]" :key="t"><i :class="{line}"
        :style="{'--c': `var(--w-${c})`}"></i>{{ t }}</span></span>
      <button v-if="hidden.length" class="ag-btn" title="Show hidden files, folders and groups"
        @click="hiddenMenu"><Icon n="hide"/>Hidden {{ hidden.length }}</button>
      <button class="ag-icon" title="Fit (0)" @click="fit"><Icon n="zoomOut"/></button>
      <button class="ag-icon" title="Reload" @click="load"><Icon n="reload"/></button>
    </div>
    <p v-if="err" class="ag-msg err">{{ err }}</p>
    <p v-else-if="data && !data.files.length" class="ag-mut none">No files.</p>
    <div ref="el" class="stage">
      <canvas ref="cv" tabindex="0" :class="{grab: hov}" @pointerdown="down" @pointermove="move" @pointerup="up"
        @pointerleave="leave" @dblclick="dbl" @contextmenu.prevent="menu" @wheel="wheel"
        @keydown="key"></canvas>
      <div v-if="card" class="card" :class="{pinned: pin}" :style="cardAt">
        <a v-if="card.file" class="ag-ref path" v-bind="link('file:' + card.path)">{{ card.path }}</a>
        <b v-else class="path">{{ card.path }}</b>
        <div class="ag-mut">{{ card.sub }}</div>
        <div v-if="card.group" class="ag-mut">In group {{ card.group }}</div>
        <div v-if="card.churn">{{ card.churn }}</div>
        <div v-if="card.fanin">{{ card.fanin }}</div>
        <a v-for="i in card.issues" :key="i.id" class="ag-ref row" v-bind="link('issue:' + i.id)">
          <i class="dot" :style="{'--c': `var(--w-${(STATES[i.status] || STATES.todo)[0]})`}"></i>
          <span class="ag-ref">{{ i.id }}</span> {{ i.title }}</a>
        <a v-for="d in card.docs" :key="d" class="ag-ref row" v-bind="link('file:' + d)">
          <Icon n="md"/> <span class="ag-ref">{{ d }}</span></a>
        <a v-for="a in card.agents" :key="a.session" class="ag-ref row" v-bind="link(a.session)">
          <Icon n="agent"/> <span class="ag-ref">{{ a.title || a.session.slice(0, 8) }}</span>
          <span class="ag-mut">{{ a.did }}{{ a.run ? '' : ', ended' }}</span></a>
      </div>
    </div>
    <ContextMenu v-if="ctxMenu" :x="ctxMenu.x" :y="ctxMenu.y" :items="ctxMenu.items" @close="ctxMenu = null"/>
  </div>
</template>

<style scoped>
.map { flex: 1; min-height: 0; display: flex; flex-direction: column; font-size: .88rem; }
.bar { display: flex; flex-wrap: wrap; gap: 6px 10px; align-items: center; padding: .5rem 1.25rem; }
.bar b { font-size: 1rem; margin-right: 4px; }
.legend { display: flex; flex-wrap: wrap; gap: 10px; margin-left: auto; font-size: .78rem; color: var(--w-muted); }
.legend > span { display: inline-flex; gap: 4px; align-items: center; }
.legend i { width: 12px; height: 9px; border-radius: 2px;
  background: color-mix(in srgb, var(--c) 45%, var(--w-surface)); }
.legend i.line { background: var(--w-surface); border: 2px solid var(--c); box-sizing: border-box; }
.stage { position: relative; flex: 1; min-height: 0; overflow: hidden; }
canvas { position: absolute; inset: 0; width: 100%; height: 100%; outline: none; touch-action: none; }
canvas.grab { cursor: pointer; }
canvas:active { cursor: grabbing; }
.card { position: absolute; z-index: 2; max-width: 26rem; padding: 6px 10px; pointer-events: none;
  background: var(--w-surface); border: 1px solid var(--w-rule); border-radius: 6px;
  box-shadow: 0 4px 16px rgb(0 0 0 / .18); font-size: .8rem; line-height: 1.45; }
.card.pinned { pointer-events: auto; }
.card .path { display: block; font: 600 .8rem ui-monospace, monospace; word-break: break-all; cursor: pointer; }
.card .row { display: flex; gap: 5px; align-items: baseline; color: inherit; cursor: pointer; }
.card .row:hover .ag-ref, .card a.path:hover { text-decoration: underline; }
.card .row .ic { align-self: center; }
.card .row .ic :deep(svg) { width: 13px; height: 13px; }
.dot { flex: none; width: 8px; height: 8px; border-radius: 50%; background: var(--c); align-self: center; }
.none { margin: 2rem; text-align: center; }
</style>
