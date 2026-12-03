<!-- Model, effort and permission mode (prefs.js); "Other…" takes any model id -->
<script setup>
import {computed, ref, watch} from 'vue'
import {prefs, models, loadModels, modelOf, EFFORTS, MODES} from '../lib/prefs.js'

const props = defineProps({model: String})  // the session's own model, if any
loadModels()

// Known models, plus the session's model and any custom id in use
const options = computed(() => {
  const l = models.value.map(m => ({value: m.value, label: `${m.name} · ${m.model}`, tip: m.description}))
  for (const v of [props.model, prefs.model]) if (v && !l.some(o => o.value === v || o.label.endsWith(v)))
    l.push({value: v, label: v, tip: 'Model id'})
  return l
})
const efforts = computed(() => modelOf(prefs.model)?.efforts || EFFORTS)
watch(efforts, e => e.includes(prefs.effort) || (prefs.effort = e.at(-1)), {immediate: true})

const pick = ref(prefs.model)
watch(pick, v => {
  if (v !== '…') return prefs.model = v
  const id = prompt('Model id (e.g. claude-opus-4-1 or claude-sonnet-5-5)', '')?.trim()
  if (id) prefs.model = id
  pick.value = prefs.model
})
</script>

<template>
  <div class="opts">
    <label>Model<select v-model="pick" name="model">
      <option v-for="o in options" :key="o.value" :value="o.value" :title="o.tip">{{ o.label }}</option>
      <option value="…">Other…</option>
    </select></label>
    <label>Effort<select v-model="prefs.effort" name="effort">
      <option v-for="e in efforts" :key="e">{{ e }}</option>
    </select></label>
    <label>Permissions<select v-model="prefs.mode" name="mode">
      <option v-for="m in MODES" :key="m">{{ m }}</option>
    </select></label>
  </div>
</template>

<style scoped>
.opts { display: grid; grid-template-columns: auto 1fr; gap: 8px 12px; align-items: center; }
.opts label { display: contents; }
.opts select { min-width: 0; }
</style>
