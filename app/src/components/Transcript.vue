<!-- A live transcript: records from the file, then the live part of a remote
     turn (streamed text, the last error, open asks).  Starts at the newest;
     follows new lines only while scrolled to the end. -->
<script setup>
import {computed, nextTick, onMounted, ref, shallowRef, watch} from 'vue'
import {state, runs} from '../lib/store.js'
import {markdown} from '../lib/format.js'
import {newLog, addRecord} from '../lib/transcript.js'
import ToolEntry from './ToolEntry.vue'
import Pre from './Pre.vue'
import AskPanel from './AskPanel.vue'

const props = defineProps({x: Object})
const box = ref()
let L = newLog(props.x.path), busy = false, again = false
const entries = shallowRef(L.entries)
const run = computed(() => runs.value[props.x.id] || {})
const partial = computed(() => markdown(run.value.partial || ''))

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
watch(run, () => follow(() => {}))
onMounted(pull)
</script>

<template>
  <div ref="box" class="ag-tx">
    <template v-for="(e, i) in entries" :key="i">
      <div v-if="e.html" class="ag-msg assistant" v-html="e.html"></div>
      <div v-else-if="e.k === 'msg'" class="ag-msg" :class="e.cls">{{ e.text }}<Pre v-if="e.out" :text="e.out"/></div>
      <ToolEntry v-else :e="e"/>
    </template>
    <div v-if="run.partial" class="ag-msg assistant" v-html="partial"></div>
    <div v-if="run.error" class="ag-msg err">{{ run.error }}</div>
    <AskPanel v-for="(a, aid) in run.asks" :key="aid" :id="x.id" :aid="aid" :a="a"/>
  </div>
</template>

<style scoped>
.ag-tx { flex: 1; min-height: 0; overflow: auto; padding: 6px 8px; background: var(--w-sunk);
  border-radius: 4px; font-size: .85rem; }
</style>
