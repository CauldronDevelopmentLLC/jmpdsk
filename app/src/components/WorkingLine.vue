<!-- What a working session does now and for how long.  Its own component:
     the clock ticks each second, and the transcript need not render again. -->
<script setup>
import {computed} from 'vue'
import {now} from '../lib/store.js'
import {dur, summary} from '../lib/format.js'

const props = defineProps({run: Object})
const doing = computed(() => {
  const r = props.run, a = r.activity
  if (!r.running) return ''
  const what = a?.kind === 'tool' ? summary(a.name, a.input) : a?.kind === 'writing' ? 'Writing…' : 'Thinking…'
  return (now.value, `Working ${dur(r.started)} · ${what}`)
})
</script>

<template>
  <div v-if="doing" class="doing"><i></i>{{ doing }}</div>
</template>

<style scoped>
.doing { display: flex; gap: 8px; align-items: center; margin: 6px 0; color: var(--w-muted);
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.doing i { flex: none; width: 9px; height: 9px; border: 2px solid var(--w-saas); border-right-color: transparent;
  border-radius: 50%; animation: spin .8s linear infinite; }
@keyframes spin { to { transform: rotate(1turn); } }
</style>
