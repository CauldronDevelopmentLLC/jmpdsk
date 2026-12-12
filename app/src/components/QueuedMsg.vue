<!-- A message the transcript does not have yet: its state and age; a queued
     one can be cancelled, a failed one retried or dropped -->
<script setup>
import {now, post, notes} from '../lib/store.js'
import {ago} from '../lib/format.js'
import Icon from './Icon.vue'

const props = defineProps({id: String, m: Object})
const act = action => post(action, {id: props.id, qid: props.m.qid})
  .then(res => res.error && (notes[props.id] = res.error))
</script>

<template>
  <div class="ag-msg user qm" :data-s="m.state">{{ m.prompt }}<div class="st">{{ m.state }} · {{ (now, ago(m.created)) }}
      <button v-if="m.state === 'failed'" class="ag-btn" @click="act('retry')"><Icon n="reload"/>Retry</button>
      <button v-if="m.state !== 'sending'" class="ag-icon" title="Cancel" @click="act('cancel')"><Icon n="x"/></button>
    </div>
    <div v-if="m.error" class="ag-msg err">{{ m.error }}</div>
  </div>
</template>

<style scoped>
.qm { opacity: .75; }
.qm[data-s=failed] { opacity: 1; border-left-color: var(--w-sbx); }
.st { display: flex; gap: 6px; align-items: center; font-size: .78rem; color: var(--w-muted); white-space: normal; }
.st .ag-btn { padding: 0 8px; font-size: .78rem; }
</style>
