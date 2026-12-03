<!-- Settings for messages sent from this browser and, with account, session id's account -->
<script setup>
import {ref} from 'vue'
import OptsPicker from './OptsPicker.vue'
import {post} from '../lib/store.js'
import {confirm, fail} from '../lib/dialog.js'
import {accountLabel} from '../lib/prefs.js'
const props = defineProps({module: String, model: String, id: String, account: String})
const emit = defineEmits(['done'])
const account = ref(props.account)

async function done() {
  emit('done')
  const a = account.value
  if (!a || a === props.account || !await confirm(`Switch this session to ${accountLabel(a)}? ` +
    'Its Claude process restarts: its background agents and timers end.', 'Switch')) return
  const res = await post('account', {id: props.id, account: a})
  if (res.error) fail(res.error)
}
</script>

<template>
  <form class="ag-form" @submit.prevent="done">
    <h3>Message settings</h3>
    <OptsPicker :module="module" :model="model" v-model:account="account"/>
    <div class="ag-btns"><button class="ag-btn pri">Done</button></div>
  </form>
</template>
