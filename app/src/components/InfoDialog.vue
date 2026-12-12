<!-- An agent's details; follows live updates -->
<script setup>
import {computed} from 'vue'
import {nodes, now, lastAction, windowOf, ctxPct} from '../lib/store.js'
import {ago, kTok} from '../lib/format.js'

const props = defineProps({id: String})
const when = t => t ? new Date(t * 1000).toLocaleString() + ` (${ago(t)} ago)` : ''
const x = computed(() => nodes.value.get(props.id))
const rows = computed(() => {
  const v = x.value
  if (!v) return []
  now.value  // ages follow the clock
  return [['Repo', v.repo], ['Directory', v.cwd], v.kind === 'agent' && ['Session', v.session],
    v.type && ['Type', v.type], ['Started', when(v.started)], ['Last event', when(v.last)],
    v.ctx && ['Context', `${kTok(v.ctx)} of ${kTok(windowOf(v))} tokens` +
      ` (${ctxPct(v).toFixed(0)}%)${v.model ? ', ' + v.model : ''}`],
    ['Last action', lastAction(v)]].filter(r => r && r[1])
})
</script>

<template>
  <div class="info">
    <h3>{{ x?.desc || id }}</h3>
    <dl>
      <template v-for="[k, v] in rows" :key="k">
        <dt>{{ k }}</dt><dd :class="{'ag-mono': k === 'Last action'}">{{ v }}</dd>
      </template>
    </dl>
  </div>
</template>

<style scoped>
.info { padding: 1rem 1.5rem 1.25rem; width: min(90vw, 40rem); }
dl { display: grid; grid-template-columns: auto 1fr; gap: 2px 12px; font-size: .85rem; margin: 0; }
dt { color: var(--w-muted); }
dd { margin: 0; overflow-wrap: anywhere; }
</style>
