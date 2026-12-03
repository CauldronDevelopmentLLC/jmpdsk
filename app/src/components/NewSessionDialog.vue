<script setup>
import {computed, ref, watch} from 'vue'
import OptsPicker from './OptsPicker.vue'
import {modules, moduleOf, can} from '../lib/store.js'
import {prefsOf} from '../lib/prefs.js'

const emit = defineEmits(['done'])
const dirs = ref([]), cwd = ref(''), prompt = ref('')
const mods = computed(() => modules.value.filter(m => m.actions.includes('new')))
const module = ref(mods.value[0]?.id)
const account = ref()
watch(module, m => account.value = can(m, 'account') ? moduleOf(m).account : undefined, {immediate: true})
fetch('/_remote/dirs').then(r => r.json()).then(d => dirs.value = d).catch(() => {})
</script>

<template>
  <form class="ag-form" @submit.prevent="emit('done', {module, cwd, prompt, account, ...prefsOf(module)})">
    <h3>New session</h3>
    <label v-if="mods.length > 1">Agent<select v-model="module">
      <option v-for="m in mods" :key="m.id" :value="m.id">{{ m.name }}</option>
    </select></label>
    <label>Directory<input v-model="cwd" list="ag-dirs" required autocomplete="off"></label>
    <datalist id="ag-dirs"><option v-for="d in dirs" :key="d" :value="d"/></datalist>
    <OptsPicker v-if="can(module, 'models')" :key="module" :module="module" v-model:account="account"/>
    <label>First prompt<textarea v-model="prompt" rows="5" required></textarea></label>
    <div class="ag-btns">
      <button type="button" class="ag-btn" @click="emit('done')">Cancel</button>
      <button class="ag-btn pri">Start</button>
    </div>
  </form>
</template>
