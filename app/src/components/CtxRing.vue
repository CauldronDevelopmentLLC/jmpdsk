<!-- Context window use as a ring, green to red as it fills -->
<script setup>
import {computed} from 'vue'
import {ctxPct, windowOf} from '../lib/store.js'
import {kTok, heat} from '../lib/format.js'

const props = defineProps({x: Object})
const p = computed(() => ctxPct(props.x))
const tip = computed(() => `Context ${kTok(props.x.ctx)} of ${kTok(windowOf(props.x))} tokens (${p.value.toFixed(0)}%)`)
</script>

<template>
  <svg v-if="x.ctx" class="ring" viewBox="0 0 20 20" role="img" :aria-label="tip">
    <title>{{ tip }}</title>
    <circle cx="10" cy="10" r="8" pathLength="100"/>
    <circle cx="10" cy="10" r="8" pathLength="100" :stroke-dasharray="`${p} 100`"
      :style="{stroke: heat(p)}"/>
  </svg>
</template>

<style scoped>
.ring { width: 1.1em; height: 1.1em; vertical-align: -.2em; transform: rotate(-90deg); cursor: help; }
circle { fill: none; stroke-width: 3.5; }
circle:first-of-type { stroke: var(--w-rule); }
</style>
