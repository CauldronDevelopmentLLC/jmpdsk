<!-- A live transcript: records from the file, then the live part of a remote
     turn (the message going out, streamed text, the last error), open asks,
     what it does now and the messages waiting.  Starts at the newest;
     follows new lines only while scrolled to the end; scrolls a new ask, or
     one opened from what waits, into view.  A session's own
     messages fork or rewind it to just before them.  Issue refs are links. -->
<script setup>
import {computed, nextTick, onMounted, onUnmounted, ref, shallowRef, watch} from 'vue'
import {state, runs, post, can, revealed} from '../lib/store.js'
import {confirm, fail} from '../lib/dialog.js'
import {openItem} from '../lib/layout.js'
import Icon from './Icon.vue'
import {setDraft} from './PromptInput.vue'
import {markdown} from '../lib/format.js'
import {newLog, addRecords, keepRecords, keyOf} from '../lib/transcript.js'
import {linkRefs, linkText} from '../lib/issues.js'
import {vCode} from '../lib/highlight.js'
import ToolEntry from './ToolEntry.vue'
import Pre from './Pre.vue'
import AskPanel from './AskPanel.vue'
import QueuedMsg from './QueuedMsg.vue'
import WorkingLine from './WorkingLine.vue'

const props = defineProps({x: Object})
const box = ref()
let L = newLog(props.x.path), busy = false, again = false
const entries = shallowRef(L.entries)
const run = computed(() => runs.value[props.x.id] || {})
const partial = computed(() => linkRefs(markdown(run.value.partial || '')))
const queue = computed(() => (run.value.queue || []).filter(m => m.state !== 'delivered'))
const sending = computed(() => queue.value.filter(m => m.state === 'sending'))
const waiting = computed(() => queue.value.filter(m => m.state !== 'sending'))

const atEnd = () => {
  const b = box.value
  return b.scrollHeight - b.scrollTop - b.clientHeight < 30
}
// Keep following the end across an update
async function follow(update) {
  const end = atEnd()
  update()
  await nextTick()
  if (end) box.value.scrollTop = box.value.scrollHeight
}

const PAGE = 200, MAX = 600  // records per load; most kept
const list = ref(), topH = ref(0), botH = ref(0)
let avg = 60  // px per record, measured
const get = (log, first, n = PAGE) =>
  fetch(`/_log?path=${encodeURIComponent(log.path)}&first=${first}&n=${n}`).then(r => r.ok ? r.json() : null)

// The spacers stand for the records not loaded, at the loaded ones' mean
// height, learned only when the window is new: learning on every page would
// move the thumb
function measure(learn) {
  const n = L.last - L.first
  if (learn && n && list.value?.offsetHeight) avg = list.value.offsetHeight / n
  topH.value = L.first * avg
  botH.value = Math.max(0, L.total - L.last) * avg
}
// Change the window with the entry at the top of the view kept in place
async function keep(change) {
  const b = box.value, top = b.getBoundingClientRect().top
  const a = [...list.value.children].find(k => k.getBoundingClientRect().bottom > top), y = a?.getBoundingClientRect().top
  change()
  await nextTick()
  measure()
  await nextTick()
  if (a?.isConnected) b.scrollTop += a.getBoundingClientRect().top - y
}

// New records at the end: loaded while the window reaches it, else only counted.
// Reading higher up, only as many as the window has room for: trimming its
// front would drop the records in view.  Held while the scrollbar is dragged
async function pull() {
  if (busy || drag) return again = true
  busy = true
  try {
    do {
      again = false
      const log = L, start = log.total < 0
      const room = atEnd() ? PAGE : Math.min(PAGE, MAX - (log.last - log.first))
      const end = log.last === log.total && room > 0, n = start ? PAGE : end ? room : 0
      const j = await get(log, start ? -1 : end ? log.last : 0, n)
      if (!j || log !== L) break
      if (!end) log.total = j.total  // at the end: once the page is in, or follow sees a spacer below
      if (start) {
        log.first = log.last = j.first
        addRecords(log, j.first, j.lines)
        log.last += j.lines.length
        await nextTick()
        measure(true)
        await nextTick()
        box.value.scrollTop = box.value.scrollHeight
      } else if (end) {
        await follow(() => {addRecords(log, log.last, j.lines); log.last += j.lines.length; log.total = j.total})
        measure()
        again ||= j.lines.length === n
        if (log.last - log.first > MAX) await keep(() => keepRecords(log, log.last - MAX, log.last))
      } else measure()
    } while (again)
  } finally {busy = false}
}

// Scrolling: near an edge of the window, the next page there (the far end
// dropped past MAX); outside it (the thumb dragged), the records at that point
async function scrolled() {
  const log = L, b = box.value
  if (busy || !b.clientHeight || log.total < 0) return
  // Within M of the window's edge: the next page there; farther out: the thumb was dragged
  const v = b.getBoundingClientRect(), w = list.value.getBoundingClientRect(), M = 4 * b.clientHeight
  const before = log.first > 0 && v.top < w.top + M, after = log.last < log.total && w.bottom - M < v.bottom
  // Only into a spacer: below the window's end is the live part (a long reply streaming)
  const out = log.last < log.total && w.bottom + M < v.top || log.first > 0 && v.bottom + M < w.top
  if (!out && !before && !after) return
  busy = true  // one load at a time, new records' too
  let ok = false
  try {
    if (out) {
      const at = Math.min(log.total - 1, Math.floor(b.scrollTop / avg)), first = Math.max(0, Math.min(log.total - PAGE, at - PAGE / 4))
      console.warn('log jump', {at, scrollTop: b.scrollTop, scrollHeight: b.scrollHeight, client: b.clientHeight, avg,
        window: [log.first, log.last], total: log.total, list: [w.top, w.bottom], view: [v.top, v.bottom]})  // TEMP: finding a jump to the start
      const j = await get(log, first)
      if (!j || log !== L) return
      log.entries.splice(0)
      log.tools.clear()
      Object.assign(log, {first, last: first + j.lines.length, total: j.total})
      addRecords(log, first, j.lines)
      await nextTick()
      measure(!drag)  // learning avg mid-drag would move the thumb under the pointer
      await nextTick()
      const e = [...list.value.querySelectorAll('[data-rec]')].find(e => +e.dataset.rec >= at)
      if (e) b.scrollTop += e.getBoundingClientRect().top - b.getBoundingClientRect().top
    } else if (before) {
      const first = Math.max(0, log.first - PAGE), j = await get(log, first, log.first - first)
      if (!j || log !== L) return
      await keep(() => {addRecords(log, first, j.lines, true); log.first = first})
      if (log.last - log.first > MAX) await keep(() => keepRecords(log, log.first, log.first + MAX))
    } else {
      const j = await get(log, log.last)
      if (!j || log !== L) return
      await keep(() => {addRecords(log, log.last, j.lines); log.last += j.lines.length; log.total = j.total})
      if (log.last - log.first > MAX) await keep(() => keepRecords(log, log.last - MAX, log.last))
    }
    ok = true
  } finally {busy = false}
  if (again) pull()  // new records came meanwhile
  else if (ok) scrolled()  // still near an edge, or the thumb moved on
}

// A drag of the scrollbar: a press beside the content, until released
let drag = false
const press = e => drag = e.target === box.value && e.offsetX > box.value.clientWidth
const release = () => {
  if (!drag) return
  drag = false
  if (again) pull()
}
onMounted(() => addEventListener('pointerup', release))
onUnmounted(() => removeEventListener('pointerup', release))

watch(() => props.x.path, p => {
  L = newLog(p)
  entries.value = L.entries
  pull()
})
watch(state, pull)
watch([run, () => props.x.asks?.length], () => follow(() => {}))

// Ask id's panel into view
const show = id => nextTick(() =>
  box.value.querySelector(`[data-ask="${CSS.escape(id)}"]`)?.scrollIntoView({block: 'nearest'}))
let asked = new Set(props.x.asks?.map(a => a.id))
watch(() => props.x.asks, as => {
  const a = as?.find(a => !asked.has(a.id))
  asked = new Set(as?.map(a => a.id))
  if (a) show(a.id)
})
watch(revealed, r => show(r.id))
onMounted(pull)

const branches = computed(() => props.x.kind === 'session' && can(props.x.agent, 'branch'))
// A new session up to just before message e, with e's text to edit and send again;
// rewind also archives this one
async function branch(e, rewind) {
  if (rewind && !await confirm('Rewind to before this message? A new session continues from there; ' +
    'this one moves to the archive, and its background agents and timers end.', 'Rewind')) return
  const r = await post('branch', {id: props.x.id, at: e.uuid, rewind})
  if (r.error) return fail(r.error)
  setDraft(r.id, r.prompt)
  openItem(r.id)
}
</script>

<template>
  <div ref="box" v-code class="ag-tx" @scroll.passive="scrolled" @pointerdown="press">
    <div :style="{height: topH + 'px'}"></div>
    <div ref="list"><template v-for="e in entries" :key="keyOf(e)">
      <div v-if="e.html && e.k !== 'note'" class="ag-msg assistant md" :data-rec="e.rec" v-html="linkRefs(e.html)"></div>
      <div v-else-if="e.k === 'msg'" class="ag-msg" :class="e.cls" :data-rec="e.rec"><span v-if="e.uuid && branches" class="acts">
        <button class="ag-icon" title="Fork: a new session from before this message" @click="branch(e)"><Icon n="fork"/></button>
        <button class="ag-icon" title="Rewind: continue from before this message" @click="branch(e, true)"><Icon n="rewind"/></button>
      </span><template v-if="e.out"><details class="ag-cmd"><summary>{{ e.text || 'Command output' }}</summary>
        <div class="ag-out md" v-html="e.out"/></details></template><span v-else v-html="linkText(e.text)"></span></div>
      <details v-else-if="e.k === 'note'" class="ag-cmd note" :class="e.cls" :data-rec="e.rec"><summary>{{ e.label }}</summary>
        <div class="ag-out md" v-html="linkRefs(e.html)"/></details>
      <ToolEntry v-else :e="e" :data-rec="e.rec"/>
    </template></div>
    <div :style="{height: botH + 'px'}"></div>
    <QueuedMsg v-for="m in sending" :key="m.qid" :id="x.id" :m="m"/>
    <div v-if="run.partial" class="ag-msg assistant md" v-html="partial"></div>
    <div v-if="run.error" class="ag-msg err">{{ run.error }}</div>
    <AskPanel v-for="a in x.asks" :key="a.id" :a="a" :data-ask="a.id"/>
    <WorkingLine :run="run"/>
    <QueuedMsg v-for="m in waiting" :key="m.qid" :id="x.id" :m="m"/>
  </div>
</template>

<style scoped>
.ag-tx { flex: 1; min-height: 0; overflow: auto; padding: 6px 8px; background: var(--w-sunk);
  border-radius: 4px; font-size: .85rem; }
.ag-msg { position: relative; }
.note > summary { color: var(--w-muted); font-family: inherit; }
.note.context :deep(pre) { max-height: 30rem; overflow: auto; white-space: pre-wrap; font-size: .8rem; }
.note.context :deep(summary) { cursor: pointer; }
.acts { position: absolute; top: 2px; right: 2px; display: none; gap: 2px; padding: 1px;
  border-radius: 4px; background: var(--w-surface); }
.ag-msg:hover .acts { display: flex; }
</style>
