<!-- Configure a terminal: its name, folder (default its current one) and
     startup command, saved in the workspace and run at each jmpdsk start and
     restart; or clear that.  It saves itself, so an error (no such folder)
     shows here with the form kept. -->
<script setup>
import {ref} from 'vue'
import {post} from '../lib/store.js'
import {listing} from '../lib/terminal.js'
import Icon from './Icon.vue'

const props = defineProps({id: String})
const emit = defineEmits(['done'])
const l = listing(props.id) || {}
const f = ref({name: l.name || '', cwd: l.conf?.cwd || l.cwd || '', cmd: l.conf?.cmd || ''})
const err = ref(''), busy = ref(false)

async function save(q) {
  busy.value = true
  const r = await post('terminal/configure', {id: props.id, ...q})
  busy.value = false
  err.value = r.error || ''
  if (!r.error) emit('done', r)
}
</script>

<template>
  <form class="ag-form" @submit.prevent="save(f)">
    <h3>Configure terminal</h3>
    <label>Name<input v-model="f.name" placeholder="The shell's title" autofocus></label>
    <label>Folder<input v-model="f.cwd" required></label>
    <label>Startup command<input v-model="f.cmd" placeholder="npm run dev"></label>
    <p v-if="err" class="ag-msg err">{{ err }}</p>
    <div class="ag-btns">
      <button v-if="l.conf" type="button" class="ag-btn" :disabled="busy" @click="save({})"><Icon n="trash"/>Clear</button>
      <button type="button" class="ag-btn" @click="emit('done')"><Icon n="x"/>Cancel</button>
      <button class="ag-btn pri" :disabled="busy"><Icon n="check"/>Save</button>
    </div>
  </form>
</template>
