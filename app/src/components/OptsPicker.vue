<!-- Model, effort and permission mode (v-model: {model, effort, mode}) of an agent's
     session; "Other…" takes any model id.  With v-model:account, also its account. -->
<script setup>
import {computed, nextTick, ref, watch} from 'vue'
import {agentOf} from '../lib/store.js'
import {models, loadModels, modelOf, EFFORTS, accountLabel} from '../lib/prefs.js'

const props = defineProps({agent: String, model: String})  // model: the session's own, if any
const prefs = defineModel({type: Object, required: true})
const account = defineModel('account')
const accounts = computed(() => [...new Set([...agentOf(props.agent)?.accounts || [], account.value])])
loadModels(props.agent)

// Known models, plus the session's model and any custom id in use
const options = computed(() => {
  const l = (models[props.agent] || []).map(m => ({value: m.value, label: `${m.name} · ${m.model}`, tip: m.description}))
  for (const v of [props.model, prefs.value.model]) if (v && !l.some(o => o.value === v || o.label.endsWith(v)))
    l.push({value: v, label: v, tip: 'Model id'})
  return l
})
const efforts = computed(() => modelOf(props.agent, prefs.value.model)?.efforts || EFFORTS)
// An effort the model lacks becomes its highest; unset stays the CLI's default
watch(efforts, e => !prefs.value.effort || e.includes(prefs.value.effort) || (prefs.value.effort = e.at(-1)),
  {immediate: true})
const modes = computed(() => agentOf(props.agent)?.modes || [])

// Other…: a field for the id, set on Enter or leaving it; empty keeps the model
const pick = ref(prefs.value.model), other = ref(''), otherEl = ref()
watch(pick, async v => {
  if (v !== '…') return prefs.value.model = v
  await nextTick()
  otherEl.value.focus()
})
function setOther() {
  const id = other.value.trim()
  if (id) prefs.value.model = id
  pick.value = prefs.value.model
  other.value = ''
}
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
    <label v-if="pick === '…'"><span></span><input ref="otherEl" v-model="other" name="model-id"
      placeholder="Model id, e.g. anthropic/claude-opus-5.5" @keydown.enter.prevent="setOther"
      @keydown.esc.prevent.stop="other = ''; setOther()" @blur="setOther"></label>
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
