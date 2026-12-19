<!-- Import sessions: a session export (jmpdsk session export) and, optionally, their new folder -->
<script setup>
import {ref} from 'vue'
import Icon from './Icon.vue'

const emit = defineEmits(['done'])
const dirs = ref([]), file = ref(), cwd = ref('')
fetch('/_remote/dirs').then(r => r.json()).then(d => dirs.value = d).catch(() => {})
</script>

<template>
  <form class="ag-form" @submit.prevent="emit('done', {file, cwd: cwd.trim()})">
    <h3>Import sessions</h3>
    <label>Export<input type="file" accept=".gz,.tgz,application/gzip" required
      @change="file = $event.target.files[0]"></label>
    <label>Folder<input v-model="cwd" list="ag-import-dirs" placeholder="As exported" autocomplete="off"></label>
    <datalist id="ag-import-dirs"><option v-for="d in dirs" :key="d" :value="d"/></datalist>
    <div class="ag-btns">
      <button type="button" class="ag-btn" @click="emit('done')"><Icon n="x"/>Cancel</button>
      <button class="ag-btn pri"><Icon n="upload"/>Import</button>
    </div>
  </form>
</template>
