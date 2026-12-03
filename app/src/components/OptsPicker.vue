<!-- Model, effort and permission mode of a module (prefs.js); "Other…" takes any model id.
     With v-model:account, also the session's account. -->
<script setup>
import {computed, ref, watch} from 'vue'
import {moduleOf} from '../lib/store.js'
import {prefsOf, models, loadModels, modelOf, EFFORTS, accountLabel} from '../lib/prefs.js'

const props = defineProps({module: String, model: String})  // model: the session's own, if any
const account = defineModel('account')
const accounts = computed(() => [...new Set([...moduleOf(props.module)?.accounts || [], account.value])])
const prefs = prefsOf(props.module)
loadModels(props.module)

// Known models, plus the session's model and any custom id in use
const options = computed(() => {
  const l = (models[props.module] || []).map(m => ({value: m.value, label: `${m.name} · ${m.model}`, tip: m.description}))
  for (const v of [props.model, prefs.model]) if (v && !l.some(o => o.value === v || o.label.endsWith(v)))
    l.push({value: v, label: v, tip: 'Model id'})
  return l
})
const efforts = computed(() => modelOf(props.module, prefs.model)?.efforts || EFFORTS)
watch(efforts, e => e.includes(prefs.effort) || (prefs.effort = e.at(-1)), {immediate: true})
const modes = computed(() => moduleOf(props.module)?.modes || [])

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
    <label v-if="account">Account<select v-model="account" name="account">
      <option v-for="a in accounts" :key="a" :value="a">{{ accountLabel(a) }}</option>
    </select></label>
    <label>Model<select v-model="pick" name="model">
      <option v-for="o in options" :key="o.value" :value="o.value" :title="o.tip">{{ o.label }}</option>
      <option value="…">Other…</option>
    </select></label>
    <label>Effort<select v-model="prefs.effort" name="effort">
      <option v-for="e in efforts" :key="e">{{ e }}</option>
    </select></label>
    <label v-if="modes.length">Permissions<select v-model="prefs.mode" name="mode">
      <option v-for="m in modes" :key="m">{{ m }}</option>
    </select></label>
  </div>
</template>

<style scoped>
.opts { display: grid; grid-template-columns: auto 1fr; gap: 8px 12px; align-items: center; }
.opts label { display: contents; }
.opts select { min-width: 0; }
</style>
