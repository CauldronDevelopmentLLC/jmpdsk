<!-- Model, effort and permission mode, remembered in this browser -->
<script setup>
import {reactive, watch} from 'vue'

const props = defineProps({model: String})
const value = defineModel({type: Object})
const OPTS = {model: ['opus', 'sonnet', 'haiku', 'fable'],
  effort: ['low', 'medium', 'high', 'xhigh', 'max'],
  mode: ['bypassPermissions', 'acceptEdits', 'default', 'plan', 'dontAsk']}
const DEF = {model: 'opus', effort: 'high', mode: 'bypassPermissions'}
const TIPS = {model: 'Model', effort: 'Effort', mode: 'Permission mode'}

const lists = {...OPTS}
if (props.model && !OPTS.model.includes(props.model)) lists.model = [props.model, ...OPTS.model]
const cur = reactive(Object.fromEntries(Object.entries(lists).map(([k, vs]) => {
  const saved = localStorage.getItem('agents-' + k)
  return [k, vs.includes(saved) ? saved : k === 'model' && props.model || DEF[k]]
})))
watch(cur, () => {
  for (const k in cur) localStorage.setItem('agents-' + k, cur[k])
  value.value = {...cur}
}, {immediate: true})
</script>

<template>
  <span class="ag-opts">
    <select v-for="(vs, k) in lists" :key="k" v-model="cur[k]" :name="k" :title="TIPS[k]">
      <option v-for="v in vs" :key="v">{{ v }}</option>
    </select>
  </span>
</template>
