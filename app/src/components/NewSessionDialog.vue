<script setup>
import {computed, ref, watch} from 'vue'
import OptsPicker from './OptsPicker.vue'
import {agents, agentOf, can} from '../lib/store.js'
import {prefsOf} from '../lib/prefs.js'
import Icon from './Icon.vue'

// A first prompt, when given (Discuss on an issue), is shown to edit
const props = defineProps({cwd: String, prompt: String})
const emit = defineEmits(['done'])
const dirs = ref([]), cwd = ref(props.cwd || ''), prompt = ref(props.prompt)
const mods = computed(() => agents.value.filter(m => m.actions.includes('new')))
const agent = ref(mods.value[0]?.id)
const account = ref()
watch(agent, m => account.value = can(m, 'account') ? agentOf(m).account : undefined, {immediate: true})
fetch('/_remote/dirs').then(r => r.json()).then(d => dirs.value = d).catch(() => {})
</script>

<template>
  <form class="ag-form" @submit.prevent="emit('done', {agent, cwd, prompt, account, ...prefsOf(agent)})">
    <h3>New session</h3>
    <label v-if="mods.length > 1">Agent<select v-model="agent">
      <option v-for="m in mods" :key="m.id" :value="m.id">{{ m.name }}</option>
    </select></label>
    <label>Directory<input v-model="cwd" list="ag-dirs" required autocomplete="off"></label>
    <datalist id="ag-dirs"><option v-for="d in dirs" :key="d" :value="d"/></datalist>
    <OptsPicker v-if="can(agent, 'models')" :key="agent" :agent="agent" :model-value="prefsOf(agent)"
      v-model:account="account"/>
    <label v-if="props.prompt">First prompt<textarea v-model="prompt" rows="4" required></textarea></label>
    <div class="ag-btns">
      <button type="button" class="ag-btn" @click="emit('done')"><Icon n="x"/>Cancel</button>
      <button class="ag-btn pri"><Icon n="add"/>Create</button>
    </div>
  </form>
</template>
