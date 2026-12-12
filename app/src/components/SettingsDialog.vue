<!-- Session id's model, effort, permission mode and account -->
<script setup>
import {reactive, ref} from 'vue'
import OptsPicker from './OptsPicker.vue'
import {post} from '../lib/store.js'
import {confirm, fail} from '../lib/dialog.js'
import {accountLabel} from '../lib/prefs.js'
import Icon from './Icon.vue'
const props = defineProps({agent: String, model: String, id: String, account: String, opts: Object})
const emit = defineEmits(['done'])
const account = ref(props.account), opts = reactive({...props.opts})

async function done() {
  emit('done')
  if (['model', 'effort', 'mode'].some(k => opts[k] !== props.opts[k])) {
    const res = await post('settings', {id: props.id, ...opts})
    if (res.error) return fail(res.error)
  }
  const a = account.value
  if (!a || a === props.account || !await confirm(`Switch this session to ${accountLabel(a)}? ` +
    'Its Claude process restarts: its background agents and timers end.', 'Switch')) return
  const res = await post('account', {id: props.id, account: a})
  if (res.error) fail(res.error)
}
</script>

<template>
  <form class="ag-form" @submit.prevent="done">
    <h3>Session settings</h3>
    <OptsPicker :agent="agent" :model="model" v-model="opts" v-model:account="account"/>
    <div class="ag-btns"><button class="ag-btn pri"><Icon n="check"/>Done</button></div>
  </form>
</template>
