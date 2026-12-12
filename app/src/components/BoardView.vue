<!-- The board: a lane per project, its issues as boxes colored by work status
     with arrows to the issues that wait on them, and under it the agents at
     work on them with their latest status line.  Lanes: the active projects
     with open issues or issues done lately, else the project picked and its
     subprojects.  Parents are left out: their children are the work.  Fetched
     again on issues events; the agents follow the store.  Boxes are drawn by
     the docs' chart engine (widgets/chart.js). -->
<script setup>
import {computed, onBeforeUnmount, onMounted, reactive, ref, watch} from 'vue'
import {changes, list, projects, projectTree, repos} from '../lib/issues.js'
import {openItem, popOut} from '../lib/layout.js'
import {busyText, lastAction, nodes, now, state} from '../lib/store.js'
import {ago} from '../lib/format.js'
import {drawLanes, newSvg} from '../../../widgets/chart.js'

const props = defineProps({repo: String})  // '' for every repo
const STATES = {done: 'done', review: 'review', doing: 'in progress', todo: 'to do', blocked: 'blocked'}
const DAYS = [[1, 'Done: last 24 hours'], [7, 'Done: last 7 days'], [0, 'Done: hidden']]
const BW = 120, GAP = 8
const f = reactive({repo: props.repo, project: '', days: 1})
const issues = ref([]), err = ref(''), el = ref()

let seq = 0, ids = 0, timer
async function load() {
  const s = ++seq, r = await list({state: 'all', ...f.repo && {repo: f.repo}})
  if (s !== seq) return
  err.value = r.error || ''
  issues.value = r.issues || []
}
watch(() => f.repo, () => {f.project = ''; load()}, {immediate: true})
const prefix = computed(() => repos.value.find(r => r.key === f.repo)?.prefix)
watch(changes, c => (!f.repo || !c.ref || c.ref.startsWith(prefix.value + '-')) &&
  (clearTimeout(timer), timer = setTimeout(load, 300)))

const key = p => p.repo + '/' + p.key
const stateOf = i => i.blocked && i.status === 'todo' ? 'blocked' : i.status
const RANK = Object.keys(STATES)
// The projects to pick: the repo's (or each repo's) tree
const options = computed(() => (f.repo ? repos.value.filter(r => r.key === f.repo) : repos.value).flatMap(r =>
  [[key(r), r.key], ...projectTree(r.key).map(t => [key(t.p), ' '.repeat(t.d + 1) + (t.p.title || t.p.key)])]))

const lanes = computed(() => {
  const since = f.days && Date.now() - f.days * 864e5, byRef = new Map(issues.value.map(i => [i.ref, i]))
  const shown = issues.value.filter(i => !i.children.length &&
    (i.state === 'open' || since && i.status === 'done' && Date.parse(i.closed) > since))
  return projects.value.filter(p => (!f.repo || p.repo === f.repo) && (f.project ? isUnder(p, f.project) : !p.state))
    .map(p => ({p, items: order(shown.filter(i => i.repo === p.repo && i.project === p.key), byRef)}))
    .filter(l => l.items.length)
})
// p is the project k (repo/key) or under it
function isUnder(p, k) {
  for (let x = p; x; x = projects.value.find(q => q.repo === p.repo && q.key === x.parent))
    if (key(x) === k) return true
}

// Done first, then review, in progress, to do and blocked; an issue after those it waits on
function order(items, byRef) {
  const depth = {}, d = i => {
    if (!(i.ref in depth)) {
      depth[i.ref] = 0
      depth[i.ref] = 1 + Math.max(-1, ...i.depends.filter(r => items.includes(byRef.get(r))).map(r => d(byRef.get(r))))
    }
    return depth[i.ref]
  }
  return items.map(i => ({...i, s: stateOf(i), note: waits(i, byRef)}))
    .sort((a, b) => RANK.indexOf(a.s) - RANK.indexOf(b.s) || d(a) - d(b) || a.n - b.n)
}
const waits = (i, byRef) => {
  const l = i.depends.filter(r => byRef.get(r)?.state !== 'closed')
  return l.length ? 'Waits on ' + l.join(', ') : ''
}
const counts = items => RANK.map(s => [s, items.filter(i => i.s === s).length]).filter(c => c[1])

// Each lane's boxes, as wide as the lane, in rows; arrows within the lane
const charts = {}
function draw() {
  for (const {p, items} of lanes.value) {
    const c = charts[key(p)]
    if (!c) continue
    c.replaceChildren()
    const width = c.clientWidth, per = Math.max(1, Math.floor((width - 4 + GAP) / (BW + GAP)))
    const id = 'board-' + ++ids, refs = new Set(items.map(i => i.ref)), svg = newSvg(c, p.title || p.key, id)
    drawLanes(svg, {id, width, items: [],
      edges: items.flatMap(i => i.depends.filter(r => refs.has(r)).map(r => [r, i.ref]))}, [['', '', null]],
      items.map((i, k) => ({id: i.ref, title: i.title, state: i.s, note: i.note, lane: '',
        row: k / per | 0, x: 2 + k % per * (BW + GAP), w: BW})))
    svg.querySelector('.lifeline').remove()
    const b = svg.getBBox()  // no margins: the lane has its own
    svg.setAttribute('viewBox', `0 ${b.y - 2} ${width} ${b.height + 4}`)
  }
}
watch(lanes, draw, {flush: 'post'})
let ro, frame
onMounted(() => {
  ro = new ResizeObserver(() => {cancelAnimationFrame(frame); frame = requestAnimationFrame(draw)})
  ro.observe(el.value)
  document.fonts?.ready.then(draw)
})
onBeforeUnmount(() => ro.disconnect())

// The agents at work on an issue: running ones named with its ref, else, in
// progress, its work event's session while it runs
const running = computed(() => [...nodes.value.values()].filter(x => x.run && ['agent', 'session'].includes(x.kind)))
function workers(i) {
  const re = new RegExp(`\\b${i.ref}\\b`), named = running.value.filter(x => re.test(x.desc))
  const s = i.status === 'doing' && nodes.value.get(i.session)
  return named.length ? named : s?.run ? [s] : []
}
// The latest status line: of a status named with the ref, else the agent's; else what it does
function line(i, x) {
  const re = new RegExp(`\\b${i.ref}\\b`), st = Object.entries(state.value.status || {}).filter(([n]) => re.test(n))
    .map(([, l]) => l.at(-1)).concat([x.status?.at(-1)]).filter(Boolean).sort((a, b) => b[0] - a[0])[0]
  return st ? {text: st[1], at: st[0]} : {text: busyText(x) || lastAction(x), at: x.last}
}
const agents = computed(() => Object.fromEntries(lanes.value.map(({p, items}) => [key(p),
  items.filter(i => i.state === 'open').flatMap(i => workers(i).map(x => ({x, i, ...line(i, x)})))])))

// A box or an agent opens its tab; with Ctrl, or in a view of one item, a browser tab
function open(e, item) {
  if (e.ctrlKey || e.metaKey || location.hash.startsWith('#view=')) popOut(item)
  else openItem(item)
}
function boxEvent(e) {
  const g = e.target.closest('.lane-box')
  if (g && (e.type === 'click' || e.key === 'Enter' || e.key === ' ')) {e.preventDefault(); open(e, 'issue:' + g.dataset.item)}
}
</script>

<template>
  <div ref="el" class="board">
    <div class="bar">
      <b>Board</b>
      <select v-model="f.repo" title="Repo"><option value="">All repos</option>
        <option v-for="r in repos" :key="r.key" :value="r.key">{{ r.key }}</option></select>
      <select v-model="f.project" title="Project and its subprojects"><option value="">Active projects</option>
        <option v-for="[k, t] in options" :key="k" :value="k">{{ t }}</option></select>
      <select v-model="f.days" title="Which done issues to show, by when they were closed">
        <option v-for="[d, t] in DAYS" :key="d" :value="d">{{ t }}</option></select>
      <span class="legend"><span v-for="(t, s) in STATES" :key="s"><svg viewBox="0 0 16 12"><g class="lane-box" :data-s="s">
        <rect x="1.5" y="1.5" width="13" height="9" rx="2"/></g></svg>{{ t }}</span></span>
    </div>
    <p v-if="err" class="ag-msg err">{{ err }}</p>
    <section v-for="{p, items} in lanes" :key="key(p)" class="lane">
      <div class="top">
        <b>{{ p.title || p.key }}</b><span v-if="p.title && p.title !== p.key || !f.repo" class="ag-mut">{{
          f.repo ? p.key : key(p) }}</span>
        <span class="counts"><span v-for="[s, n] in counts(items)" :key="s" :data-s="s">{{ n }} {{ STATES[s] }}</span></span>
      </div>
      <div :ref="c => charts[key(p)] = c" class="chart" @click="boxEvent" @keydown="boxEvent"></div>
      <div v-if="agents[key(p)].length" class="agents">
        <div v-for="a in agents[key(p)]" :key="a.x.id + a.i.ref" class="agent" :title="a.text"
            @click="open($event, a.x.id)">
          <span class="dot"></span><span class="name">{{ a.x.desc }}</span>
          <a class="ref" @click.stop="open($event, 'issue:' + a.i.ref)">{{ a.i.ref }}</a>
          <span class="txt">{{ a.text }}</span><span class="age">{{ (now, a.at && ago(a.at)) }}</span>
        </div>
      </div>
    </section>
    <p v-if="!lanes.length && !err" class="ag-mut none">No {{ f.project ? '' : 'active ' }}project has open issues
      or issues done lately.</p>
  </div>
</template>

<style scoped>
.board { flex: 1; min-height: 0; overflow: auto; padding: .75rem 1.25rem 2rem; font-size: .88rem; }
.bar { display: flex; flex-wrap: wrap; gap: 6px 10px; align-items: center; margin-bottom: 10px; }
.bar b { font-size: 1rem; margin-right: 4px; }
.legend { display: flex; flex-wrap: wrap; gap: 10px; margin-left: auto; font-size: .78rem; color: var(--w-muted); }
.legend > span { display: inline-flex; gap: 3px; align-items: center; }
.legend svg { width: 16px; height: 12px; }
.legend .lane-box { cursor: default; }
.lane { margin-bottom: 10px; padding: 6px 10px; border: 1px solid var(--w-rule); border-radius: 6px; }
.top { display: flex; flex-wrap: wrap; gap: 2px 10px; align-items: baseline; }
.top .ag-mut { font-size: .78rem; }
.counts { display: flex; gap: 10px; margin-left: auto; font-size: .78rem; color: var(--w-muted); }
.counts [data-s=doing] { color: var(--w-warn); }
.counts [data-s=review] { color: var(--w-worker); }
.counts [data-s=done] { color: var(--w-ok); }
.counts [data-s=blocked] { color: var(--w-sbx); }
.chart { margin-top: 4px; }
.chart :deep(.pg-diagram) { margin: 0; overflow: visible; }
.chart :deep(svg) { min-width: 0; }
.agents { display: flex; flex-direction: column; gap: 1px; padding-top: 4px; border-top: 1px solid var(--w-rule); }
.agent { display: grid; grid-template-columns: auto minmax(6rem, 14rem) auto minmax(0, 1fr) auto; gap: 8px;
  align-items: baseline; padding: 1px 4px; border-radius: 4px; font-size: .8rem; cursor: pointer; }
.agent:hover { background: color-mix(in srgb, currentColor 6%, transparent); }
.dot { width: 7px; height: 7px; border-radius: 50%; background: var(--w-saas); align-self: center; }
.name, .txt { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ref { font: .76rem ui-monospace, monospace; color: var(--w-saas); }
.ref:hover { text-decoration: underline; }
.txt, .age { color: var(--w-muted); }
.age { font: .74rem ui-monospace, monospace; font-variant-numeric: tabular-nums; }
.none { margin: 2rem; text-align: center; }
</style>
