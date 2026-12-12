<!-- A live transcript: records from the file, then the live part of a remote
     turn (the message going out, streamed text, the last error), open asks,
     what it does now and the messages waiting.  Starts at the newest;
     follows new lines only while scrolled to the end; scrolls a new ask, or
     one opened from what waits, into view.  A session's own
     messages fork or rewind it to just before them.  Issue refs are links. -->
<script setup>
import {computed, nextTick, onMounted, ref, shallowRef, watch} from 'vue'
import {state, runs, now, post, can, revealed} from '../lib/store.js'
import {confirm, fail} from '../lib/dialog.js'
import {openItem} from '../lib/layout.js'
import Icon from './Icon.vue'
import {setDraft} from './PromptInput.vue'
import {dur, markdown, summary} from '../lib/format.js'
import {newLog, addRecord} from '../lib/transcript.js'
import {linkRefs, linkText} from '../lib/issues.js'
import {vCode} from '../lib/highlight.js'
import ToolEntry from './ToolEntry.vue'
import Pre from './Pre.vue'
import AskPanel from './AskPanel.vue'
import QueuedMsg from './QueuedMsg.vue'

const props = defineProps({x: Object})
const box = ref()
let L = newLog(props.x.path), busy = false, again = false
const entries = shallowRef(L.entries)
const run = computed(() => runs.value[props.x.id] || {})
const partial = computed(() => linkRefs(markdown(run.value.partial || '')))
const queue = computed(() => (run.value.queue || []).filter(m => m.state !== 'delivered'))
const sending = computed(() => queue.value.filter(m => m.state === 'sending'))
const waiting = computed(() => queue.value.filter(m => m.state !== 'sending'))
const doing = computed(() => {
  const r = run.value, a = r.activity
  if (!r.running) return ''
  const what = a?.kind === 'tool' ? summary(a.name, a.input) : a?.kind === 'writing' ? 'Writing…' : 'Thinking…'
  return (now.value, `Working ${dur(r.started)} · ${what}`)
})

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

// Fetch new lines; one fetch at a time, again if asked meanwhile
async function pull() {
  if (busy) return again = true
  busy = true
  try {
    do {
      again = false
      const log = L, r = await fetch(`/_log?path=${encodeURIComponent(log.path)}&offset=${log.offset}`)
      if (!r.ok || log !== L) break
      const j = await r.json(), first = log.offset < 0
      await follow(() => j.lines.forEach(x => addRecord(log, x)))
      if (first) box.value.scrollTop = box.value.scrollHeight
      again ||= log.offset < j.offset && j.offset < j.size
      log.offset = j.offset
    } while (again)
  } finally {busy = false}
}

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
  <div ref="box" v-code class="ag-tx">
    <template v-for="(e, i) in entries" :key="i">
      <div v-if="e.html" class="ag-msg assistant" v-html="linkRefs(e.html)"></div>
      <div v-else-if="e.k === 'msg'" class="ag-msg" :class="e.cls"><span v-if="e.uuid && branches" class="acts">
        <button class="ag-icon" title="Fork: a new session from before this message" @click="branch(e)"><Icon n="fork"/></button>
        <button class="ag-icon" title="Rewind: continue from before this message" @click="branch(e, true)"><Icon n="rewind"/></button>
      </span><template v-if="e.out"><details class="ag-cmd"><summary>{{ e.text || 'Command output' }}</summary>
        <div class="ag-out" v-html="e.out"/></details></template><span v-else v-html="linkText(e.text)"></span></div>
      <ToolEntry v-else :e="e"/>
    </template>
    <QueuedMsg v-for="m in sending" :key="m.qid" :id="x.id" :m="m"/>
    <div v-if="run.partial" class="ag-msg assistant" v-html="partial"></div>
    <div v-if="run.error" class="ag-msg err">{{ run.error }}</div>
    <AskPanel v-for="a in x.asks" :key="a.id" :a="a" :data-ask="a.id"/>
    <div v-if="doing" class="doing"><i></i>{{ doing }}</div>
    <QueuedMsg v-for="m in waiting" :key="m.qid" :id="x.id" :m="m"/>
  </div>
</template>

<style scoped>
.ag-tx { flex: 1; min-height: 0; overflow: auto; padding: 6px 8px; background: var(--w-sunk);
  border-radius: 4px; font-size: .85rem; }
.doing { display: flex; gap: 8px; align-items: center; margin: 6px 0; color: var(--w-muted);
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.doing i { flex: none; width: 9px; height: 9px; border: 2px solid var(--w-saas); border-right-color: transparent;
  border-radius: 50%; animation: spin .8s linear infinite; }
@keyframes spin { to { transform: rotate(1turn); } }
.ag-msg { position: relative; }
.acts { position: absolute; top: 2px; right: 2px; display: none; gap: 2px; padding: 1px;
  border-radius: 4px; background: var(--w-surface); }
.ag-msg:hover .acts { display: flex; }
</style>
