<!-- Log in to Claude on the server: the CLI's sign-in URL, then the code the
     sign-in page shows goes back to it -->
<script setup>
import {ref} from 'vue'
import {post} from '../lib/store.js'
import Icon from './Icon.vue'
const props = defineProps({agent: String})
const emit = defineEmits(['done'])
const url = ref(''), code = ref(''), error = ref(''), busy = ref(false)

async function run(body) {
  busy.value = true
  error.value = ''
  const res = await post('login', {agent: props.agent, ...body})
  busy.value = false
  error.value = res.error || ''
  return res
}

async function start() {
  code.value = url.value = ''
  url.value = (await run({})).url || ''
}

async function send() {
  if (!(await run({code: code.value})).error) emit('done')
  else url.value = ''  // the CLI gave up: a new login needs a new URL
}

const cancel = () => post('login', {agent: props.agent, cancel: true}).then(() => emit('done'))
start()
</script>

<template>
  <form class="ag-form" @submit.prevent="url ? send() : start()">
    <h3>Log in to Claude</h3>
    <p v-if="busy && !url" class="ag-mut">Starting the login…</p>
    <template v-if="url">
      <p>1. <a :href="url" target="_blank" rel="noopener noreferrer">Open the sign-in page</a> and sign in
        with your Claude subscription.</p>
      <label>2. Paste the code the page shows<input v-model="code" required autocomplete="off" autofocus></label>
    </template>
    <p v-if="error" class="ag-msg err">{{ error }}</p>
    <div class="ag-btns">
      <span v-if="busy && url" class="ag-mut">Logging in…</span>
      <button type="button" class="ag-btn" @click="cancel"><Icon n="x"/>Cancel</button>
      <button class="ag-btn pri" :disabled="busy"><Icon :n="url ? 'login' : 'reload'"/>{{ url ? 'Log in' : 'Try again' }}</button>
    </div>
  </form>
</template>
