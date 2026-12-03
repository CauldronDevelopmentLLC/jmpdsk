<!-- A session's Claude Code timers with a countdown to each next fire -->
<script setup>
import {computed} from 'vue'
import {nodes, now} from '../lib/store.js'
import {cronText, until, ago} from '../lib/format.js'

const props = defineProps({id: String})
const x = computed(() => nodes.value.get(props.id))
const left = t => (now.value, t.next ? until(t.next) : 'never')
</script>

<template>
  <div class="timers">
    <h2>Timers <span class="ag-mut">{{ x?.session }}</span></h2>
    <p v-if="!x" class="ag-mut">No timers left.</p>
    <div v-for="t in x?.timers" :key="t.id" class="timer">
      <div class="line">
        <b :title="t.cron">{{ cronText(t.cron) }}</b>
        <span class="pg-pill" :data-s="t.recurring ? 'running' : 'idle'">
          {{ t.recurring ? 'recurring' : 'one-shot' }}</span>
        <span>next in <b class="ag-mono">{{ left(t) }}</b></span>
        <span class="ag-mut">created {{ ago(t.created) }} ago</span>
      </div>
      <details v-if="t.prompt.includes('\n') || 120 < t.prompt.length">
        <summary>{{ t.prompt.split('\n')[0].slice(0, 120) }}</summary><pre>{{ t.prompt }}</pre>
      </details>
      <div v-else class="prompt">{{ t.prompt }}</div>
    </div>
  </div>
</template>

<style scoped>
.timers { overflow: auto; padding: .75rem 1.25rem; }
h2 { margin: 0 0 .75rem; font-size: 1.15rem; display: flex; gap: 10px; align-items: baseline; }
h2 span { font-size: .9rem; font-weight: 400; }
.timer { padding: .5rem .75rem; margin-bottom: .5rem; border: 1px solid var(--w-rule); border-radius: 6px; }
.line { display: flex; flex-wrap: wrap; gap: 4px 14px; align-items: center; font-size: .9rem; }
details, .prompt { margin-top: 4px; font-size: .85rem; }
summary { cursor: pointer; color: var(--w-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
pre { white-space: pre-wrap; margin: 4px 0 0 1rem; padding: 4px 6px; background: var(--w-sunk);
  border-radius: 3px; font-size: .8rem; }
</style>
