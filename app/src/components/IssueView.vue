<!-- An issue, laid out like GitHub's: the title, its state, Edit (the title)
     and Discuss; the thread, where the description, comments and questions are
     cards (the description and comments edited in place, with their earlier
     versions) and everything else a short log line, with the comment box and state actions;
     a sidebar with the fields, each editable in place, the links and the page.
     Images are log lines that open in the image dialog; markdown shows them as ![alt](name).
     Fetched again when an issues event names it or what it depends on.  A new issue's page (draft, its project) has the title, the description and the sidebar's
     fields, set here until Create. -->
<script setup>
import {computed, ref, watch, watchEffect} from 'vue'
import {useCopy} from '../lib/clipboard.js'
import {active, api, changes, draftDone, labelDefs, labelsOf, linkRefs, linkText, projectOptions, projects, repos,
  stateClass, stateText, titles, who, workText, PRIORITIES, RESOLUTIONS, SIZES} from '../lib/issues.js'
import {closeTab, openItem, tabOf} from '../lib/layout.js'
import {itemOfUrl} from '../lib/files.js'
import {newSession, nodes} from '../lib/store.js'
import {confirm} from '../lib/dialog.js'
import {ago, base, markdown} from '../lib/format.js'
import {vCode} from '../lib/highlight.js'
import Icon from './Icon.vue'
import Questions from './Questions.vue'
import LabelChip from './LabelChip.vue'
import LabelPicker from './LabelPicker.vue'
import PickList from './PickList.vue'
import SplitButton from './SplitButton.vue'
import {usePicker, fileSource, issueSource} from '../lib/picker.js'

const props = defineProps({id: String, draft: String})
const isNew = props.draft != null, url = '/_issues' + (isNew ? '' : '/' + props.id)
const x = ref(null), err = ref(''), busy = ref(false), comment = ref(''), picker = ref(), imgErr = ref('')

const load = () => isNew || api(url).then(r => {
  if (r.error) return err.value = r.error
  x.value = r
  titles[r.ref] = r.title
})
load()
watch(changes, c => (!c.ref || c.ref === props.id || x.value?.depends.includes(c.ref)) && load())

async function call(path, method, body) {
  busy.value = true
  const r = await api(url + path, method, body)
  busy.value = false
  err.value = r.error || ''
  if (!r.error) load()
  return r
}
const set = fields => isNew ? Object.assign(x.value, fields) : call('', 'PATCH', fields)
const vFocus = {mounted: (el, b) => b.value !== false && el.focus()}
const when = at => ago(Date.parse(at) / 1000)
const date = at => new Date(at).toLocaleString()

// Edit: the title; Enter saves, Escape cancels.  The description ('body') or a
// comment (its event id) is edited in place, in body; Ctrl+Enter saves.
const editing = ref(false), title = ref(''), ed = ref(null), body = ref('')
// "#" in the description and comment boxes picks an issue, "@" a file
const bodyTa = ref(), commentTa = ref(), srcs = [issueSource(() => x.value?.repo), fileSource(() => x.value?.repo)]
const bodyPk = usePicker(body, bodyTa, srcs), commentPk = usePicker(comment, commentTa, srcs)

// Depends on: a ref picked in the box, by words or #ref, is added; x removes one
const dep = ref(''), depTa = ref()
const depPk = usePicker(dep, depTa, [{re: /^#?(\S.*)$/, find: w => issueSource(() => x.value.repo).find(w)
  .then(l => l.filter(i => i.key !== x.value.ref && !x.value.depends.includes(i.key)))}])
watch(dep, v => /^[A-Z]+-\d+ $/.test(v) && (dep.value = '', setDepends([...x.value.depends, v.trim()])))
const setDepends = l => set({depends: x.value.depends = l})
const setBodyTa = el => el && (bodyTa.value = el)  // the one box open, in a card of the thread
function edit() {
  title.value = x.value.title
  editing.value = true
}
function save() {
  const t = title.value.trim()
  editing.value = false
  if (t && t !== x.value.title) set({title: t})
}
let was
function editText(it) {
  ed.value = it.id
  body.value = was = it.e.data.text
}
function saveText() {
  const id = ed.value
  ed.value = null
  if (body.value !== was) id === 'body' ? set({body: body.value}) : call('/comments/' + id, 'PATCH', {text: body.value})
}
// Earlier versions of the description or a comment, newest first, each as written then: {text, author, at}
const versions = it => (it.e.data.edits || []).map((v, k, l) => ({text: v.old, author: k ? l[k - 1].by : it.e.author,
  at: k ? l[k - 1].at : it.e.at})).reverse()
const hist = ref(null)  // the card whose versions show

// Discuss: a new session in the repo's folder (the one named after it) on the
// issue, logged in the thread, opened in a tab
async function discuss() {
  const {ref: r, title, repo} = x.value, dirs = await api('/_remote/dirs')
  const id = await newSession({cwd: [].concat(dirs).find(d => base(d) === repo),
    prompt: `Discuss ${r}: ${title}. Read it with \`jmpdsk issue show ${r}\`.`})
  if (id) call('/sessions', 'POST', {id, title: 'Discuss ' + r})
}
// A session's title as the store has it, archived too, else as logged
const sessionTitle = (id, title) => nodes.value.get(id)?.title || title || id.slice(0, 8)

// A new issue: in the draft's project, else the first; in that project's repo, keeping the labels
// that repo has.  Create posts it and its tab shows it.
if (isNew) {
  x.value = {project: props.draft, priority: 'normal', size: '', labels: [], depends: [], children: [], refs: []}
  watchEffect(() => {
    x.value.project ||= projects.value[0]?.key
    x.value.repo = projects.value.find(p => p.key === x.value.project)?.repo
  })
  watch(() => x.value.repo && labelsOf(x.value.repo), l => l && labelDefs[x.value.repo] &&
    set({labels: x.value.labels.filter(n => l.some(d => d.name === n))}))
}
async function create() {
  const t = title.value.trim(), {project, priority, size, labels} = x.value
  const r = t && await call('', 'POST', {issue: {title: t, body: body.value, project, priority, size, labels}})
  if (r && !r.error) draftDone(props.draft, r.ref)
}

// The sidebar's fields: a click edits one, the sidebar's edit all of them.
// Closed issues show their resolution as their state; a new issue is open.
const field = ref('')
const FIELDS = {...!isNew && {State: 'state'}, Priority: 'priority', Size: 'size'}
const STATES = [['open', 'open'], ...RESOLUTIONS.map(r => ['closed:' + r, 'closed: ' + r])]
const options = f => f === 'state' ? STATES :
  (f === 'priority' ? PRIORITIES : SIZES).map(v => [v, v || '–'])
const value = f => f === 'state' && x.value.state === 'closed' ? 'closed:' + x.value.resolution : x.value[f]
const shown = f => options(f).find(o => o[0] === value(f))?.[1] ?? value(f)
const on = f => field.value === f || field.value === '*'
function open(f) {
  if (field.value && f !== '*') return
  field.value = field.value ? '' : f
}
const close = f => field.value === f && (field.value = '')
function pick(f, v) {
  close(f)
  const [state, resolution] = v.split(':')
  set(f !== 'state' ? {[f]: v} : resolution ? {state, resolution} : {state})
}
// A label on or off, shown at once, as the picker stays open for more
function setLabel(l, on) {
  x.value.labels = on ? [...x.value.labels, l] : x.value.labels.filter(n => n !== l)
  set({labels: x.value.labels})
}

// The project under its repo, its key, moved within the repo; links to issues (with their state),
// docs and artifacts; a commit has none
const byKey = computed(() => new Map(projects.value.map(p => [p.key, p])))
const project = computed(() => {
  const l = []
  for (let p = byKey.value.get(x.value.project); p?.parent; p = byKey.value.get(p.parent)) l.unshift(p)
  return l
})
const isIssue = r => /^[A-Z]+-\d+$/.test(r)
const itemOf = r => isIssue(r) ? 'issue:' + r : r.startsWith('/') ? itemOfUrl(r) : r.startsWith('artifact:') ? r : null
const label = r => r.startsWith('/') ? base(r) : r.startsWith('artifact:') ? nodes.value.get(r)?.desc || r : r
const issueOf = r => active.value.find(i => i.ref === r) ?? {state: 'closed'}  // active: every issue not closed
const links = computed(() => [['Parent', x.value.parent ? [x.value.parent] : []], ['Blocks', x.value.blocks || []],
  ['Children', x.value.children], ['Refs', x.value.refs]].filter(l => l[1].length))
// A link to a tab item opens its tab; with Ctrl, or in a view of one item, a browser tab
const hrefOf = item => '/#view=' + encodeURIComponent(item)
const go = (e, item) => e.ctrlKey || e.metaKey || location.hash.startsWith('#view=') || (e.preventDefault(), openItem(item))

// Where the issue was made: the page, the element (role and name, else its tag and text), its heading,
// component and selector.  Show on page opens the page for the notes extension to find and flash it.
const a = computed(() => x.value.anchor || {})
const page = computed(() => a.value.page?.url ?? a.value.page)
const show = computed(() => page.value.replace(/#.*/, '') + '#jmpdsk=' + x.value.ref)
const element = computed(() => a.value.role ? a.value.role + (a.value.name ? ` "${a.value.name}"` : '') :
  a.value.selector?.split(/[\s>+~]+/).at(-1).match(/^[a-z][\w-]*/i)?.[0])
const {copied, copy: copyIt} = useCopy()
const copy = () => copyIt(a.value.selector)

// The thread: comments and open or answered questions are cards; other
// events are log lines.  Field edits merge into one line for a run of them by
// an author within five minutes of its first; every other change has its own.
// A withdrawn question is a log line that opens to show it.
const val = v => Array.isArray(v) ? v.join(', ') || 'none' : v && typeof v === 'object' ? '' : v || 'none'
const LOG = {
  edit: d => d.field === 'body' ? ['edited the description'] : ['set', `${d.field} ${val(d.new)}`],
  state: d => d.resolution ? ['closed this as', d.resolution] :
    d.new === 'open' && d.old !== 'doing' ? ['reopened this'] : ['set', 'state ' + d.new],
  depends: d => d.add ? ['added dependency', d.add] : ['removed dependency', d.remove],
  ref: d => d.add ? ['added ref', d.add] : ['removed ref', d.remove],
  work: d => [d.session ? 'is working on this in' : 'is working on this'], review: () => ['marked this ready for review'],
  answer: () => ['answered a question'], withdrawn: () => ['removed a question'], image: () => ['added an image'],
}
const line = e => LOG[e.kind]?.(e.data) ?? [e.kind]
// "set priority high · size M": a verb once for a run of it
const text = log => log.map((p, i) => p[0] !== log[i - 1]?.[0] ? p.join(' ') : p[1]).filter(Boolean).join(' · ')
const thread = computed(() => {
  const ev = x.value.events, byId = new Map(ev.map(e => [e.id, e]))
  // The description first, as a comment is: its edits the issue's
  const edits = ev.filter(e => e.kind === 'edit' && e.data.field === 'body').map(e => ({at: e.at, by: e.author, old: e.data.old}))
  const out = [{id: 'body', e: {kind: 'comment', author: x.value.author, at: x.value.created,
    data: {text: x.value.body, edited: x.value.edited, edits}}}]
  const answers = new Map(ev.filter(e => e.kind === 'answer').map(e => [e.data.question, e]))
  const gone = new Set(ev.filter(e => e.kind === 'withdrawn').map(e => e.data.question))
  for (const e of ev) {
    const last = out.at(-1), q = e.kind === 'withdrawn' && byId.get(e.data.question)
    // Old state events to doing or done: their work or review event says it
    if (e.kind === 'created' || gone.has(e.id) || e.kind === 'state' && ['doing', 'done'].includes(e.data.new)) continue
    if (e.kind === 'comment' || e.kind === 'question') out.push({id: e.id, e, answer: answers.get(e.id)})
    else if (e.kind === 'edit' && last?.e.kind === 'edit' && last.log && last.e.author === e.author &&
        Date.parse(e.at) - Date.parse(byId.get(last.id).at) < 3e5) {
      last.log.push(line(e))
      last.e = e
    } else out.push({id: e.id, e, q, answer: q && answers.get(q.id), log: [line(e)]})
  }
  return out
})
const askOf = a => a && {answers: a.data.answers,
  annotations: Object.fromEntries(Object.entries(a.data.notes || {}).map(([q, notes]) => [q, {notes}]))}
const asking = it => !it.answer && x.value.state !== 'closed'

// The server closes a decision as completed once answered
const answer = (e, a) => call('/answers', 'POST', {question: e.id, ...a})
const withdraw = async e => await confirm('Remove this question? It stays in the thread, no longer open.', 'Remove') &&
  call('/withdrawals', 'POST', {question: e.id})

// Images, from the picker or pasted: each named from its file, a pasted one image-<time>, unique in the issue
const EXT = {'image/png': 'png', 'image/jpeg': 'jpg', 'image/gif': 'gif', 'image/webp': 'webp'}
const shot = name => `${url}/shots/${encodeURIComponent(name)}`
// Markdown; ![alt](name) shows the issue's image name
const md = t => linkRefs(markdown(t, false, n => x.value.shots.some(s => s.name === n) && shot(n)))
async function upload(files, pasted) {
  const names = new Set(x.value.shots.map(s => s.name)), errs = []
  busy.value = true
  for (const f of files) {
    const ext = EXT[f.type]
    if (!ext) {errs.push(`${f.name}: not a PNG, JPEG, GIF or WebP image`); continue}
    const stem = pasted ? 'image-' + new Date().toISOString().replace(/\D/g, '').slice(0, 14) :
      f.name.replace(/\.[^.]*$/, '').replace(/[^\w-]+/g, '-').replace(/^-|-$/g, '').slice(0, 64) || 'image'
    let name = `${stem}.${ext}`
    for (let k = 2; names.has(name); k++) name = `${stem.slice(0, 63 - String(k).length)}-${k}.${ext}`
    names.add(name)
    const r = await api(shot(name), 'PUT', f)
    if (r.error) errs.push(`${f.name}: ${r.error}`)
  }
  busy.value = false
  imgErr.value = errs.join('\n')
  load()
}
function paste(e) {
  const files = [...e.clipboardData.files].filter(f => f.type.startsWith('image/'))
  if (files.length) {e.preventDefault(); upload(files, true)}
}

async function send() {
  if (!comment.value.trim()) return
  const r = await call('/comments', 'POST', {text: comment.value})
  if (!r.error) comment.value = ''
  return r
}
// Close, as the reason picked, or reopen, like GitHub's: the comment, if any, first
const REASONS = {completed: ['done', 'Done, closed, fixed, resolved'], 'not planned': ['skip', "Won't fix, can't repro, stale"],
  duplicate: ['copy', 'Duplicate of another issue']}
const reasons = RESOLUTIONS.map(v => ({v, t: 'Close as ' + v, n: REASONS[v][0], d: REASONS[v][1]}))
const reason = ref('completed')
const closeText = computed(() => comment.value.trim() ? 'Close with comment' :
  reason.value === 'completed' ? 'Close' : 'Close as ' + reason.value)
// Closing an issue closes its tab too, unless locked or alone in a browser tab
async function setState(s) {
  const e = (await send())?.error || (await set(s))?.error
  const f = !e && s.state === 'closed' && !location.hash.startsWith('#view=') && tabOf('issue:' + props.id)
  if (f && !f[1].locked) closeTab(...f)
}
</script>

<template>
  <div v-if="x" v-code class="issue">
    <header>
      <h2 v-if="isNew"><span class="ag-mut">New issue</span>
        <input v-model="title" v-focus class="t-in" placeholder="Title" @keydown.enter="create"></h2>
      <template v-else><h2><span class="ag-mut">{{ x.ref }}</span>
        <input v-if="editing" v-model="title" v-focus class="t-in" @keydown.enter="save" @keydown.esc="editing = false">
        <span v-else class="t">{{ x.title }}</span>
        <button v-if="!editing" class="ag-btn" title="Edit the title" @click="edit"><Icon n="edit"/>Edit</button>
        <button class="ag-btn" title="Start an agent session on this issue" @click="discuss"><Icon n="discuss"/>Discuss</button></h2>
      <div class="meta">
        <span class="st" :data-s="stateClass(x)">{{ stateText(x) }}</span>
        <span v-if="workText(x)" class="wk" :data-s="x.status">{{ workText(x) }}</span>
        <span v-if="x.blocked" class="pg-pill" data-s="stopped">blocked</span>
        <span class="ag-mut"><b :data-who="who(x.author)">{{ x.author }}</b> opened this
          <span :title="date(x.created)">{{ when(x.created) }} ago</span>
          · {{ x.comments }} comment{{ x.comments === 1 ? '' : 's' }}</span>
      </div></template>
    </header>
    <p v-if="err" class="ag-msg err">{{ err }}</p>

    <div class="cols">
      <main v-if="isNew">
        <section class="card pk">
          <PickList :p="bodyPk"/>
          <textarea :ref="setBodyTa" v-model="body" rows="12" placeholder="Description; Ctrl+Enter creates"
            @keydown.ctrl.enter="create"></textarea>
          <div class="ag-btns">
            <button class="ag-btn" @click="draftDone(draft)"><Icon n="x"/>Cancel</button>
            <button class="ag-btn pri" :disabled="busy || !title.trim()" @click="create"><Icon n="add"/>Create</button></div>
        </section>
      </main>
      <main v-else>
        <template v-for="it in thread" :key="it.id">
          <details v-if="it.q" class="log">
            <summary><b :data-who="who(it.e.author)">{{ it.e.author }}</b> removed a question
              <span :title="date(it.e.at)">· {{ when(it.e.at) }} ago</span></summary>
            <section class="card">
              <div class="card-h" :data-who="who(it.q.author)"><b>{{ it.q.author }}</b><span class="ag-mut">asked · {{ when(it.q.at) }} ago</span></div>
              <div class="cb"><Questions :input="it.q.data" :ask="askOf(it.answer)" readonly/></div>
            </section>
          </details>
          <div v-else-if="it.e.kind === 'session'" class="log"><b :data-who="who(it.e.author)">{{ it.e.author }}</b> started
            session <a :href="hrefOf(it.e.data.id)" target="_blank" @click="go($event, it.e.data.id)">{{ sessionTitle(it.e.data.id, it.e.data.title) }}</a> <span
            :title="date(it.e.at)">· {{ when(it.e.at) }} ago</span></div>
          <div v-else-if="it.log" class="log"><b :data-who="who(it.e.author)">{{ it.e.author }}</b> <span v-html="linkText(text(it.log))"></span> <a
            v-if="it.e.kind === 'image'" class="ag-img" :href="shot(it.e.data.name)">{{ it.e.data.name }}</a><a
            v-if="it.e.kind === 'work' && it.e.data.session" :href="hrefOf(it.e.data.session)" target="_blank"
            @click="go($event, it.e.data.session)">{{ sessionTitle(it.e.data.session) }}</a> <span
            :title="date(it.e.at)">· {{ when(it.e.at) }} ago</span></div>
          <section v-else class="card" :class="{ask: it.e.kind === 'question' && asking(it)}">
            <div class="card-h" :data-who="who(it.e.author)"><b>{{ it.e.author }}</b>
              <span class="ag-mut" :title="date(it.e.at)">{{ it.e.kind === 'question' ? 'asked · ' : '' }}{{ when(it.e.at) }} ago</span>
              <button v-if="it.e.data.edited" class="edited ag-mut" :title="date(it.e.data.edited) + '; show the earlier versions'"
                @click="hist = hist === it.id ? null : it.id">· edited {{ when(it.e.data.edited) }} ago</button>
              <button v-if="it.e.kind === 'comment' && ed !== it.id" class="ag-icon" title="Edit" @click="editText(it)"><Icon
                n="edit"/></button>
              <button v-if="it.e.kind === 'question' && asking(it)" class="ag-icon" title="Remove this question"
                :disabled="busy" @click="withdraw(it.e)"><Icon n="x"/></button></div>
            <div v-if="hist === it.id" class="hist">
              <details v-for="v in versions(it)" :key="v.at"><summary><b>{{ v.author }}</b> ·
                <span :title="date(v.at)">{{ when(v.at) }} ago</span></summary>
                <div class="ag-out md" v-html="md(v.text || '')"></div></details></div>
            <div v-if="ed === it.id" class="cb pk">
              <PickList :p="bodyPk"/>
              <textarea :ref="setBodyTa" v-model="body" v-focus rows="10" @keydown.ctrl.enter="saveText" @keydown.esc="ed = null"></textarea>
              <div class="ag-btns"><span class="ag-mut">Ctrl+Enter saves</span>
                <button class="ag-btn" @click="ed = null"><Icon n="x"/>Cancel</button>
                <button class="ag-btn pri" :disabled="busy" @click="saveText"><Icon n="check"/>Save</button></div>
            </div>
            <div v-else-if="it.e.kind === 'comment' && it.e.data.text" class="cb ag-out md" v-html="md(it.e.data.text)"></div>
            <p v-else-if="it.e.kind === 'comment'" class="cb ag-mut">No description.</p>
            <div v-else class="cb"><Questions :key="it.id + ':' + !!it.answer" :input="it.e.data" :ask="askOf(it.answer)"
              :readonly="!asking(it)" :busy="busy" @submit="a => answer(it.e, a)"/></div>
          </section>
        </template>

        <section class="card pk">
          <PickList :p="commentPk"/>
          <textarea ref="commentTa" v-model="comment" rows="4" placeholder="Leave a comment; Ctrl+Enter sends"
            @keydown.ctrl.enter="send" @paste="paste"></textarea>
          <p v-if="imgErr" class="ag-msg err">{{ imgErr }}</p>
          <div class="ag-btns">
            <button class="ag-btn add" :disabled="busy" title="Add PNG, JPEG, GIF or WebP images; or paste one"
              @click="picker.click()"><Icon n="image"/>Add image</button>
            <input ref="picker" type="file" accept="image/png,image/jpeg,image/gif,image/webp" multiple hidden
              @change="upload([...$event.target.files]); $event.target.value = ''">
            <button v-if="x.state === 'closed'" class="ag-btn" :disabled="busy" @click="setState({state: 'open'})"><Icon
              n="issue"/>{{ comment.trim() ? 'Reopen with comment' : 'Reopen' }}</button>
            <SplitButton v-else v-model="reason" :items="reasons" :disabled="busy"
              @click="setState({state: 'closed', resolution: reason})"><Icon :n="REASONS[reason][0]"/>{{ closeText }}</SplitButton>
            <button class="ag-btn pri" :disabled="busy || !comment.trim()" @click="send"><Icon n="comment"/>Comment</button>
          </div>
        </section>
      </main>

      <aside>
        <div class="side-h">Details<button class="ag-icon" :class="{on: field === '*'}" title="Edit the fields"
          @click="open('*')"><Icon n="edit"/></button></div>
        <dl>
          <template v-for="(f, name) in FIELDS" :key="f">
            <dt>{{ name }}</dt>
            <dd class="ed" @click="open(f)">
              <select v-if="on(f)" v-focus="field === f" :value="value(f)" @change="pick(f, $event.target.value)"
                @blur="close(f)"><option v-for="[v, t] in options(f)" :key="v" :value="v">{{ t }}</option></select>
              <template v-else>{{ shown(f) }}</template></dd>
          </template>
          <dt>Labels</dt>
          <dd><LabelPicker class="ed" :repo="x.repo" :checked="x.labels" title="Labels" @toggle="setLabel"><LabelChip
            v-for="l in x.labels" :key="l" :repo="x.repo" :name="l"/><template v-if="!x.labels.length">–</template></LabelPicker></dd>
          <dt>Project</dt>
          <dd class="ed" :class="{blk: !on('project')}" @click="open('project')">
            <select v-if="on('project')" v-focus="field === 'project'" :value="x.project"
              @change="pick('project', $event.target.value)" @blur="close('project')">
              <option v-for="[v, t] in isNew ? repos.flatMap(r => projectOptions(r.key)) : projectOptions(x.repo)" :key="v"
                :value="v">{{ t }}</option></select>
            <template v-else><template v-for="(p, n) in project" :key="p.key">{{ n ? ' › ' : '' }}<a v-if="itemOfUrl(p.doc)" :href="hrefOf(itemOfUrl(p.doc))"
              target="_blank" :title="p.doc" @click.stop="go($event, itemOfUrl(p.doc))">{{ p.title }}</a><template v-else>{{ p.title }}</template></template>
            <template v-if="!project.length">{{ x.repo }}</template>
            <span v-if="x.key" class="ag-mut key"> · {{ x.key }}</span></template></dd>
          <template v-if="!isNew">
            <dt>Depends on</dt>
            <dd class="refs deps"><span v-for="r in x.depends" :key="r">
              <a :href="hrefOf(itemOf(r))" target="_blank" :title="titles[r] || r" @click="go($event, itemOf(r))">{{ r }}</a>
              <span class="st" :data-s="stateClass(issueOf(r))">{{ stateText(issueOf(r)) }}</span>
              <button class="ag-icon" title="Remove" @click="setDepends(x.depends.filter(d => d !== r))"><Icon n="x"/></button></span>
              <span class="add"><PickList :p="depPk"/><input ref="depTa" v-model="dep" placeholder="Add: words or #ref"></span></dd>
          </template>
          <template v-for="[name, refs] in links" :key="name">
            <dt>{{ name }}</dt>
            <dd class="refs"><span v-for="r in refs" :key="r">
              <a v-if="itemOf(r)" :href="hrefOf(itemOf(r))" target="_blank" :title="titles[r] || r"
                @click="go($event, itemOf(r))">{{ label(r) }}</a>
              <span v-else class="ag-mono">{{ r }}</span>
              <span v-if="isIssue(r)" class="st" :data-s="stateClass(issueOf(r))">{{ stateText(issueOf(r)) }}</span></span></dd>
          </template>
        </dl>
        <div v-if="x.anchor" class="side-h">Location<a v-if="page" :href="show" target="_blank" rel="noopener"
          title="Open the page and flash the element">Show on page</a></div>
        <dl v-if="x.anchor">
          <template v-if="page">
            <dt>Page</dt>
            <dd><a :href="page" :title="page" target="_blank" rel="noopener">{{ a.page.title ||
              page.replace(/^\w+:\/\/[^/]+/, '') || page }}</a></dd>
          </template>
          <template v-if="element">
            <dt>Element</dt>
            <dd>{{ element }}<span v-if="!a.name && a.text?.trim()" class="ag-mut txt" :title="a.text.trim()">“{{
              a.text.trim() }}”</span></dd>
          </template>
          <template v-if="a.context"><dt>Context</dt><dd>{{ a.context }}</dd></template>
          <template v-if="a.components?.length || a.file">
            <dt>Component</dt>
            <dd>{{ a.components?.[0] }}<span v-if="a.file" class="ag-mono ag-mut">{{ a.file }}</span></dd>
          </template>
          <template v-if="a.selector">
            <dt>Selector</dt>
            <dd class="sel"><span class="ag-mono">{{ a.selector }}</span><button class="ag-icon"
              :title="copied ? 'Copied' : 'Copy the selector'" @click="copy"><Icon :n="copied ? 'check' : 'copy'"/></button></dd>
          </template>
          <template v-if="a.region"><dt>Region</dt><dd class="ag-mut">a region inside it</dd></template>
        </dl>
      </aside>
    </div>
  </div>
  <p v-else-if="err" class="ag-msg err gone">{{ err }}</p>
</template>

<style scoped>
.issue { flex: 1; min-height: 0; overflow: auto; padding: 1rem 1.5rem 2rem; container-type: inline-size;
  font-size: .9rem; }
.issue > * { max-width: 72rem; }
header { padding-bottom: .75rem; margin-bottom: 1rem; border-bottom: 1px solid var(--w-rule); }
h2 { margin: 0 0 .4rem; font-size: 1.35rem; font-weight: 500; display: flex; gap: 10px; align-items: baseline; }
h2 .t { flex: 1; min-width: 0; overflow-wrap: anywhere; }
h2 .ag-mut { font-weight: 400; }
h2 .ag-btn { flex: none; }
.t-in { flex: 1; font-size: 1.1rem; }
.meta { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.meta b { font-weight: 600; }
.cols { display: grid; grid-template-columns: minmax(0, 1fr) 15rem; gap: 1.5rem; align-items: start; }
@container (max-width: 700px) { .cols { grid-template-columns: minmax(0, 1fr); } }
main { display: flex; flex-direction: column; gap: .6rem; }
a { color: var(--w-saas); }

.card { border: 1px solid var(--w-rule); border-radius: 6px; background: var(--w-surface); }
.card.ask { border-color: var(--w-saas); }
.card-h { display: flex; gap: 6px; align-items: center; padding: 5px 12px; font-size: .82rem;
  border-radius: 6px 6px 0 0; }
.card-h .ag-icon { margin-left: auto; }
.card-h .edited { padding: 0; border: 0; background: none; font: inherit; cursor: pointer; }
.card-h .edited:hover { text-decoration: underline; }
.hist { padding: 4px 12px; border-top: 1px solid var(--w-rule); background: var(--w-sunk); font-size: .82rem; }
.hist summary { cursor: pointer; }
.hist .ag-out { margin: 4px 0 8px; padding: 6px 10px; border-radius: 4px; background: var(--w-surface); }
.cb { margin: 0; padding: 8px 12px; background: none; line-height: 1.5; }
p.cb { padding: 10px 12px; }
textarea { width: 100%; box-sizing: border-box; resize: vertical; font-size: .88rem; display: block; }
.pk { position: relative; }
.card > textarea { border: 0; border-radius: 6px 6px 0 0; padding: 8px 12px; outline-offset: -2px; }
.card > .ag-btns { margin: 0; padding: 8px; border-top: 1px solid var(--w-rule); }
.card > .err { margin: 0; padding: 6px 12px; }
.ag-btns .add { margin-right: auto; }

.log { position: relative; margin: 0 0 0 14px; padding-left: 16px; font-size: .82rem; color: var(--w-muted); }
.log::before { content: ""; position: absolute; left: 0; top: .5em; width: 7px; height: 7px; border-radius: 50%;
  background: var(--w-rule); }
.log b { font-weight: 600; }
.log summary { cursor: pointer; list-style: none; }
.log summary::after { content: " ▸"; }
.log[open] summary::after { content: " ▾"; }
.log .card { margin-top: 6px; color: var(--w-ink); font-size: .9rem; }

aside { font-size: .85rem; }
.side-h { display: flex; align-items: center; justify-content: space-between; padding-bottom: 4px;
  margin-bottom: 6px; border-bottom: 1px solid var(--w-rule); font-weight: 600; }
.side-h .on { color: var(--w-saas); }
.side-h:not(:first-child) { margin-top: 1.25rem; }
.side-h a { font-weight: 400; font-size: .8rem; }
dl + dl { margin-top: 6px; }
.txt { display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.sel { flex-wrap: nowrap; align-items: start; }
.sel .ag-mono { font-size: .75rem; flex: 1; min-width: 0; }
.sel .ag-icon { flex: none; margin-top: -3px; }
.sel .ic svg { width: 14px; height: 14px; }
dl { display: grid; grid-template-columns: auto minmax(0, 1fr); gap: 6px 12px; margin: 0; }
dt { color: var(--w-muted); }
dd { margin: 0; display: flex; flex-wrap: wrap; gap: 2px 6px; align-items: baseline; overflow-wrap: anywhere; }
.ed { cursor: pointer; border-radius: 3px; }
.ed:hover { background: color-mix(in srgb, currentColor 6%, transparent); }
.ed select, .ed input { flex: 1; min-width: 0; }
.ed option { color: var(--w-ink); background: var(--w-surface); }
.blk { display: block; }
.key { white-space: nowrap; }
.refs { flex-direction: column; gap: 2px; }
.refs > span { display: flex; gap: 6px; align-items: center; }
.refs .st { padding: 0 6px; font-size: .72rem; }
.deps .add { position: relative; }
.deps input { width: 100%; min-width: 0; font: inherit; font-size: .85rem; }
dd .lp :deep(button) { flex-wrap: wrap; text-align: left; }
.gone { margin: 1rem 1.25rem; }
</style>
