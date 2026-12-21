<!-- A repo's issues, laid out like GitHub's: the repo, a search box and New issue; a box
     with Open and Closed and their counts, filters and sort over one line per
     issue, a page at a time; j and k move, Enter opens.  The search box holds
     the query as tags (is:open label:bug) and words, typed or set by the
     filters.  The words and the project go to the server, the rest filters
     here.  Fetched again on the repo's issues events.
     The project picked in the filter, the repo itself by default, can be
     edited and shows its description.
     Checked rows take bulk changes, like GitHub's; x checks the cursor's. -->
<script setup>
import {computed, nextTick, reactive, ref, watch} from 'vue'
import {vCode} from '../lib/highlight.js'
import {api, changes, editLabels, editProjects, ftsQuery, linkRefs, list, newIssue, projectOptions, projects, projectTree,
  stateClass, stateText, who, workText, PRIORITIES, RESOLUTIONS} from '../lib/issues.js'
import {openItem, popOut} from '../lib/layout.js'
import {itemOfUrl} from '../lib/files.js'
import {confirm} from '../lib/dialog.js'
import {ago, base, markdown} from '../lib/format.js'
import Icon from './Icon.vue'
import LabelChip from './LabelChip.vue'
import LabelPicker from './LabelPicker.vue'
import RepoSelect from './RepoSelect.vue'

const props = defineProps({repo: String})
const PAGE = 100
const SORTS = {new: 'Newest', old: 'Oldest', updated: 'Recently updated', comments: 'Most commented'}
const by = (k, d = 1) => (a, b) => d * (a[k] > b[k]) - d * (a[k] < b[k]) || b.n - a.n
const ORDER = {new: by('created', -1), old: by('created'), updated: by('updated', -1), comments: by('comments', -1)}
const AUTHORS = ['owner', 'agent']
const f = reactive({repo: props.repo, q: 'is:open '})
const issues = ref([]), err = ref(''), n = ref(PAGE), cur = ref(-1), el = ref()

// The query's tags, like GitHub's: is: and label: (each one, all of them),
// project:, priority:, author:, sort:, a value with spaces quoted; other
// words are the search's.  is: is open or closed, or a work status (the
// server's) or blocked
const TAGS = ['is', 'label', 'project', 'priority', 'author', 'sort']
const tokens = () => [...f.q.matchAll(/(\w+):("[^"]*"?|\S*)|"[^"]*"?|\S+/g)]
  .map(([m, k, v]) => TAGS.includes(k) ? {m, k, v: v.replace(/^"|"$/g, '')} : {m})
const t = computed(() => {
  const t = {label: [], is: [], words: []}
  for (const {m, k, v} of tokens()) !k ? t.words.push(m) : v && (Array.isArray(t[k]) ? t[k].push(v) : t[k] = v)
  return t
})
// Set tag k to v, none to drop it; a label or is: is added or, off, removed
function tag(k, v, on = true) {
  const l = tokens().filter(x => x.k !== k || ['label', 'is'].includes(k) && x.v !== v).map(x => x.m)
  if (v && on) l.push(`${k}:${/[\s"]/.test(v) ? `"${v.replace(/"/g, '')}"` : v}`)
  f.q = l.join(' ') + ' '
}
const project = computed(() => t.value.project || f.repo)
const STATUS = {todo: 'todo', doing: 'in progress', review: 'review', blocked: 'blocked', done: 'done', dropped: 'dropped'}
const oc = computed(() => t.value.is.find(v => v === 'open' || v === 'closed'))
const status = computed(() => t.value.is.filter(v => v in STATUS))
const setOC = v => {tag('is', oc.value, false); tag('is', v)}
const setStatus = v => {status.value.forEach(s => tag('is', s, false)); tag('is', v)}
const words = computed(() => ftsQuery(t.value.words.join(' ')))

let seq = 0, timer
async function load() {
  const s = ++seq, q = words.value
  const r = await list({project: project.value, state: 'all', ...q && {q}})
  if (s !== seq) return
  err.value = r.error || ''
  issues.value = r.issues || []
}
watch(project, load, {immediate: true})
watch(words, () => {clearTimeout(timer); timer = setTimeout(load, 200)})
const prefix = computed(() => projects.value.find(p => p.key === f.repo)?.prefix)
watch(changes, c => (!c.ref || c.ref.startsWith(prefix.value + '-')) && load())
watch(() => f.repo, () => tag('project'))  // another repo's projects
watch(projects, ps => t.value.project && !ps.some(p => p.repo === f.repo && p.key === t.value.project) &&
  tag('project'))  // renamed or deleted
watch(() => f.q, () => {
  n.value = PAGE
  cur.value = -1
  picked.clear()
})

// The repo's projects as a tree; the one picked (or the repo), a new one under it
const tree = computed(() => projectTree(f.repo))
const sel = computed(() => projects.value.find(p => p.key === project.value))
const setProject = k => tag('project', k !== f.repo && k)

const matches = computed(() => issues.value.filter(i => (!t.value.priority || i.priority === t.value.priority) &&
  (!t.value.author || [i.author, who(i.author)].includes(t.value.author)) &&
  t.value.label.every(l => i.labels.includes(l)) && status.value.every(s => s === 'blocked' ? i.blocked : i.status === s)))
const closed = computed(() => matches.value.filter(i => i.state === 'closed').length)
const shown = computed(() => matches.value.filter(i => !oc.value || (i.state === 'closed') === (oc.value === 'closed')).sort(ORDER[t.value.sort] || ORDER.new))
const page = computed(() => shown.value.slice(0, n.value))

const when = at => ago(Date.parse(at) / 1000)
const hrefOf = item => '/#view=' + encodeURIComponent(item)
// A row opens its issue's tab, as the project's doc link does; with Ctrl, or
// in a view of one item, a browser tab
function open(e, item) {
  if (e.ctrlKey || e.metaKey || location.hash.startsWith('#view=')) popOut(item)
  else openItem(item)
}
function key(e) {
  if (e.target.matches('input, select, textarea')) return
  const d = {j: 1, k: -1}[e.key]
  if (d) {
    cur.value = Math.max(0, Math.min(page.value.length - 1, cur.value + d))
    nextTick(() => el.value.querySelector('.row.cur')?.scrollIntoView({block: 'nearest'}))
  } else if (e.key === 'Enter' && page.value[cur.value]) open(e, 'issue:' + page.value[cur.value].ref)
  else if (e.key === 'x' && page.value[cur.value]) check(e, cur.value)
}

// Checked rows by ref.  Shift checks the range from the last one clicked.
const picked = reactive(new Set()), chosen = computed(() => issues.value.filter(i => picked.has(i.ref)))
const all = computed(() => page.value.length && page.value.every(i => picked.has(i.ref)))
let last = -1
function check(e, k) {
  const on = !picked.has(page.value[k].ref), [a, b] = e.shiftKey && last >= 0 ? [last, k].sort((a, b) => a - b) : [k, k]
  page.value.slice(a, b + 1).forEach(i => on ? picked.add(i.ref) : picked.delete(i.ref))
  last = k
}
const checkAll = () => all.value ? picked.clear() : page.value.forEach(i => picked.add(i.ref))

// Bulk changes: a PATCH for each checked issue that the change alters, four
// at a time, then the errors by ref.  The issues event refreshes the list.
const STATES = [...RESOLUTIONS.map(r => ['closed:' + r, 'Close as ' + r]), ['open', 'Reopen']]
// The checked issues' labels: on all of them, on some
const onAll = computed(() => [...new Set(chosen.value.flatMap(i => i.labels))]
  .filter(l => chosen.value.every(i => i.labels.includes(l))))
const onSome = computed(() => [...new Set(chosen.value.flatMap(i => i.labels))].filter(l => !onAll.value.includes(l)))
const bulk = reactive({n: 0, of: 0, errs: []})
const unless = fields => i => Object.entries(fields).some(([k, v]) => i[k] !== v) && fields

async function apply(patch) {
  const q = [...chosen.value], errs = []
  Object.assign(bulk, {n: 0, of: q.length, errs})
  const run = async () => {
    for (let i; (i = q.shift()); bulk.n++) {
      const p = patch(i), r = p && await api('/_issues/' + i.ref, 'PATCH', p)
      if (r?.error) errs.push(`${i.ref}: ${r.error}`)
    }
  }
  await Promise.all([run(), run(), run(), run()])
  bulk.of = 0
  picked.clear()
}
const setLabel = (l, on) => apply(i => i.labels.includes(l) !== on &&
  {labels: on ? [...i.labels, l] : i.labels.filter(x => x !== l)})
async function act(field, e) {
  const v = e.target.value
  e.target.value = ''
  const [state, resolution] = v.split(':')
  if (field !== 'state') return apply(unless({[field]: v}))
  if (resolution && picked.size > 1 && !await confirm(`Close ${picked.size} issues as ${resolution}?`, 'Close')) return
  apply(unless(resolution ? {state, resolution} : {state}))
}
</script>

<template>
  <div ref="el" class="list" tabindex="-1" @keydown="key">
    <div class="bar">
      <RepoSelect v-model="f.repo"/>
      <label class="search"><Icon n="search"/><input v-model="f.q" type="search" placeholder="Search issues"
        title="Words and tags: is:open, is:closed, is:review (todo, doing, blocked, done, dropped), label:bug, project:key, priority:high, author:owner, sort:updated"></label>
      <button class="ag-btn" title="The repo's work by project" @click="open($event, 'board:' + f.repo)"><Icon n="board"/>Board</button>
      <button class="ag-btn" @click="editLabels(f.repo)"><Icon n="labels"/>Labels</button>
      <button class="ag-btn" @click="editProjects(f.repo)"><Icon n="editProject"/>Projects</button>
      <button class="ag-btn pri" @click="newIssue(project)"><Icon n="add"/>New issue</button>
    </div>
    <div v-if="sel && (sel.parent || sel.body || sel.doc)" class="proj">
      <div><b>{{ sel.title }}</b><span v-if="sel.state" class="pg-pill" :data-s="sel.state">{{ sel.state }}</span>
        <a v-if="itemOfUrl(sel.doc)" :href="hrefOf(itemOfUrl(sel.doc))" :title="sel.doc" @click.prevent="open($event, itemOfUrl(sel.doc))">{{ base(sel.doc) }}</a>
        <span v-if="sel.next" class="ag-mut">Next: {{ sel.next }}</span></div>
      <div v-if="sel.body" v-code class="ag-out md" v-html="linkRefs(markdown(sel.body))"></div>
    </div>
    <p v-if="err" class="ag-msg err">{{ err }}</p>
    <p v-if="bulk.errs.length" class="ag-msg err">{{ bulk.errs.join('\n') }}<button class="ag-icon" title="Dismiss"
      @click="bulk.errs = []"><Icon n="x"/></button></p>
    <div class="box">
      <div class="head">
        <input type="checkbox" :checked="all" :indeterminate="picked.size > 0 && !all" title="Check the issues shown"
          @change="checkAll">
        <button :class="{on: oc === 'open'}" @click="setOC('open')"><Icon n="issue"/>{{ matches.length - closed }} Open</button>
        <button :class="{on: oc === 'closed'}" @click="setOC('closed')"><Icon n="check"/>{{ closed }} Closed</button>
        <span v-if="bulk.of" class="filters ag-mut">Changing {{ bulk.n }} of {{ bulk.of }}…</span>
        <span v-else-if="picked.size" class="filters"><b>{{ picked.size }} selected</b>
          <select title="State" @change="act('state', $event)"><option value="" hidden>State</option>
            <option v-for="[v, t] in STATES" :key="v" :value="v">{{ t }}</option></select>
          <select title="Priority" @change="act('priority', $event)"><option value="" hidden>Priority</option>
            <option v-for="p in PRIORITIES" :key="p">{{ p }}</option></select>
          <LabelPicker :repo="f.repo" :checked="onAll" :mixed="onSome" title="Add or remove labels"
            @toggle="setLabel">Label<Icon n="chev"/></LabelPicker>
          <select title="Move to a project" @change="act('project', $event)"><option value="" hidden>Project</option>
            <option v-for="[k, t] in projectOptions(f.repo)" :key="k" :value="k">{{ t }}</option></select>
        </span>
        <span v-else class="filters">
          <select :value="project" :class="{set: project !== f.repo}" title="Project" @change="setProject($event.target.value)">
            <option :value="f.repo">Project</option>
            <option v-for="p in tree" :key="p.p.key" :value="p.p.key">{{ ' '.repeat(p.d) + p.p.title }}</option></select>
          <LabelPicker :repo="f.repo" :checked="t.label" title="Issues with all of these labels" :class="{set: t.label.length}"
            @toggle="(l, on) => tag('label', l, on)">Label<Icon n="chev"/></LabelPicker>
          <select :value="status[0] || ''" :class="{set: status.length}" title="Work status" @change="setStatus($event.target.value)">
            <option value="">Status</option><option v-for="(s, k) in STATUS" :key="k" :value="k">{{ s }}</option></select>
          <select :value="t.priority || ''" :class="{set: t.priority}" title="Priority" @change="tag('priority', $event.target.value)">
            <option value="">Priority</option><option v-for="p in PRIORITIES" :key="p">{{ p }}</option></select>
          <select :value="t.author || ''" :class="{set: t.author}" title="Author" @change="tag('author', $event.target.value)">
            <option value="">Author</option><option v-for="a in AUTHORS" :key="a">{{ a }}</option></select>
          <select :value="t.sort || 'new'" title="Sort" @change="tag('sort', $event.target.value !== 'new' && $event.target.value)">
            <option v-for="(s, k) in SORTS" :key="k" :value="k">{{ s }}</option></select>
        </span>
      </div>
      <div v-for="(i, k) in page" :key="i.ref" class="row" :class="{cur: k === cur, on: picked.has(i.ref)}"
          @click="open($event, 'issue:' + i.ref)">
        <input type="checkbox" :checked="picked.has(i.ref)" @click.stop="check($event, k)">
        <span class="st-dot" :data-s="stateClass(i)" :title="stateText(i)"></span>
        <div class="main">
          <a class="t" :href="hrefOf('issue:' + i.ref)" @click.prevent>{{ i.title }}</a>
          <span v-if="workText(i)" class="wk" :data-s="i.status" title="Show these" @click.stop="setStatus(i.status)">{{ workText(i) }}</span>
          <LabelChip v-for="l in i.labels" :key="l" :repo="f.repo" :name="l" @click.stop="tag('label', l)"/>
          <div class="sub">{{ i.ref }} opened <span :title="new Date(i.created).toLocaleString()">{{ when(i.created) }} ago</span>
            by <span :title="i.author">{{ who(i.author) }}</span><template v-if="i.project !== f.repo"> ·
            project <a @click.stop="setProject(i.project)">{{ i.project }}</a></template></div>
        </div>
        <span class="marks">
          <span v-if="i.blocked" class="blocked" :title="'Depends on ' + i.depends.join(', ') + '. Click: show the blocked'"
            @click.stop="setStatus('blocked')">blocked</span>
          <span v-if="i.questions" class="q" :title="`${i.questions} open question(s)`"><Icon n="alert"/>{{ i.questions }}</span>
          <span class="c" :title="`${i.comments} comment(s)`"><template v-if="i.comments"><Icon n="comment"/>{{ i.comments }}</template></span>
        </span>
      </div>
      <p v-if="!shown.length" class="none ag-mut">No {{ oc ? oc + ' ' : '' }}issues match.</p>
      <button v-if="shown.length > n" class="more" @click="n += PAGE">Show more · {{ shown.length - n }} left</button>
    </div>
  </div>
</template>

<style scoped>
.list { flex: 1; min-height: 0; overflow: auto; padding: 1rem 1.5rem 2rem; font-size: .9rem; outline: 0; }
.list > * { max-width: 72rem; }
.bar { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }
.bar > .ag-btn { flex: none; }
.search { flex: 1 1 12rem; display: flex; align-items: center; gap: 6px; padding: 0 8px; border: 1px solid var(--w-rule);
  border-radius: 6px; color: var(--w-muted); background: var(--w-surface); }
.search:focus-within { border-color: var(--w-saas); }
.search input { flex: 1; min-width: 0; padding: 5px 0; border: 0; outline: 0; font-size: .88rem; background: none; }
.proj { margin-bottom: 12px; padding: 6px 12px; border-left: 3px solid var(--w-saas); }
.proj > div:first-child { display: flex; flex-wrap: wrap; gap: 4px 10px; align-items: baseline; }
.proj a { color: var(--w-saas); }
.proj .ag-out { max-height: 9em; overflow: auto; margin: 2px 0 0; padding: 0; line-height: 1.4; }
.ag-msg .ag-icon { float: right; }
.box { border: 1px solid var(--w-rule); border-radius: 6px; }
/* The head stays in view, for the bulk changes of rows checked further down */
.head { position: sticky; top: -1rem; z-index: 1; display: flex; flex-wrap: wrap; gap: 4px 14px; align-items: center;
  padding: 8px 12px;
  border-bottom: 1px solid var(--w-rule); border-radius: 6px 6px 0 0;
  background: color-mix(in srgb, var(--w-sunk) 45%, var(--w-surface)); }
.head > button { display: flex; gap: 5px; align-items: center; padding: 0; border: 0; background: none;
  font: inherit; color: var(--w-muted); cursor: pointer; }
.head > button.on { color: var(--w-ink); font-weight: 600; }
.filters { margin-left: auto; display: flex; flex-wrap: wrap; gap: 4px; align-items: center; }
.filters b { margin-right: 6px; }
.filters :is(select, .lp) { field-sizing: content; max-width: 14rem; border-color: transparent; background: none; color: var(--w-muted); cursor: pointer; }
.filters :is(select, .lp):hover { color: var(--w-ink); }
.filters :is(select, .lp).set { color: var(--w-ink); font-weight: 600; }
.filters .lp { padding: 1px 4px; font-size: .85em; }
.filters .lp :deep(svg) { width: 12px; height: 12px; }
/* The open list takes no background from the select: the theme's, not the browser's white */
.filters :is(option, optgroup) { color: var(--w-ink); background: var(--w-surface); font-weight: 400; }
.row { display: grid; grid-template-columns: auto auto minmax(0, 1fr) auto; gap: 10px; align-items: start;
  padding: 6px 12px; border-top: 1px solid var(--w-rule); cursor: pointer; }
.head + .row { border-top: 0; }
.row:hover, .row.cur { background: color-mix(in srgb, currentColor 4%, transparent); }
.row.on { background: color-mix(in srgb, var(--w-saas) 10%, transparent); }
.row.cur { box-shadow: inset 2px 0 0 var(--w-saas); }
input[type=checkbox] { margin: .25em 0 0; cursor: pointer; }
.head input[type=checkbox] { margin: 0; }
.st-dot { margin-top: .45em; }
.main { min-width: 0; }
.t { margin-right: 4px; font-weight: 600; color: var(--w-ink); text-decoration: none; overflow-wrap: anywhere; }
.row:hover .t { color: var(--w-saas); }
.main .lbl { margin-right: 4px; cursor: pointer; }
.main .wk { margin-right: 4px; }
.main .wk, .marks .blocked { cursor: pointer; }
.sub { margin-top: 1px; font-size: .78rem; color: var(--w-muted); }
.sub a:hover { color: var(--w-saas); text-decoration: underline; }
.marks { display: flex; gap: 12px; align-items: center; padding-top: 2px; font-size: .78rem; color: var(--w-muted); }
.marks > span { display: inline-flex; gap: 3px; align-items: center; }
.marks .c { min-width: 2.2rem; justify-content: flex-end; }
.marks :deep(svg) { width: 14px; height: 14px; }
.blocked { color: var(--w-sbx); font-weight: 600; }
.q { color: var(--w-warn); }
.none { margin: 0; padding: 2rem; text-align: center; }
.more { display: block; width: 100%; padding: 8px; border: 0; border-top: 1px solid var(--w-rule);
  border-radius: 0 0 6px 6px; background: none; font: inherit; font-size: .85rem; color: var(--w-saas); cursor: pointer; }
.more:hover { background: color-mix(in srgb, currentColor 4%, transparent); }
</style>
