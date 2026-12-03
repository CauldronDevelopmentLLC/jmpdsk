<script setup>
import {ref} from 'vue'
import OptsPicker from './OptsPicker.vue'
import {prefs} from '../lib/prefs.js'

const emit = defineEmits(['done'])
const dirs = ref([]), cwd = ref(''), prompt = ref('')
fetch('/_remote/dirs').then(r => r.json()).then(d => dirs.value = d).catch(() => {})
</script>

<template>
  <form class="ag-form" @submit.prevent="emit('done', {cwd, prompt, ...prefs})">
    <h3>New session</h3>
    <label>Directory<input v-model="cwd" list="ag-dirs" required autocomplete="off"></label>
    <datalist id="ag-dirs"><option v-for="d in dirs" :key="d" :value="d"/></datalist>
    <OptsPicker/>
    <label>First prompt<textarea v-model="prompt" rows="5" required></textarea></label>
    <div class="ag-btns">
      <button type="button" class="ag-btn" @click="emit('done')">Cancel</button>
      <button class="ag-btn pri">Start</button>
    </div>
  </form>
</template>
