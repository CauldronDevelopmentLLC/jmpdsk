<!-- A session or agent: title with state and details, the running tool,
     status lines, the live transcript and the input -->
<script setup>
import {computed, ref, watch} from 'vue'
import {nodes, now, busyText, can, runs, post} from '../lib/store.js'
import {ago} from '../lib/format.js'
import {openDialog, fail} from '../lib/dialog.js'
import Icon from './Icon.vue'
import Transcript from './Transcript.vue'
import PromptInput from './PromptInput.vue'
import InfoDialog from './InfoDialog.vue'
import CtxRing from './CtxRing.vue'
import SettingsDialog from './SettingsDialog.vue'
import {optsOf, loadModels, modelLabel, accountOf, accountLabel} from '../lib/prefs.js'

const props = defineProps({id: String})
const x = computed(() => nodes.value.get(props.id))
const mod = computed(() => x.value?.kind === 'session' ? x.value.agent : '')  // remote actions are a session's
const prefs = computed(() => can(mod.value, 'models') ? optsOf(x.value) : null)
watch(prefs, p => p && loadModels(mod.value), {immediate: true})
const account = computed(() => accountOf(x.value))
const settings = () => openDialog(SettingsDialog, {agent: mod.value, model: x.value.model, id: x.value.id,
  account: account.value, opts: prefs.value})

// A running background agent of a session this server drives
const stoppable = computed(() => x.value?.kind === 'agent' && x.value.st === 'running' && runs.value[x.value.sid] &&
  can(x.value.agent, 'stop_agent'))
const stopping = ref(false)
const stop = async () => {
  stopping.value = true
  const r = await post('stop_agent', {id: x.value.sid, agent: x.value.id})
  stopping.value = false
  if (r.error) fail(r.error)
}

const busy = computed(() => (now.value, x.value && busyText(x.value)))
const lines = computed(() => (now.value, (x.value?.status || []).slice().reverse()
  .map(s => ({text: s[1], age: ago(s[0])}))))
</script>

<template>
  <div v-if="x" class="agent">
    <h2><span class="t">{{ x.desc }}</span> <span class="pg-pill" :data-s="x.st">{{ x.st }}</span> <CtxRing :x="x"/>
      <button class="ag-icon" title="Details" @click="openDialog(InfoDialog, {id})"><Icon n="info"/></button>
      <button v-if="prefs" class="opts" title="The session's model, effort and account"
        @click="settings">{{ modelLabel(mod, prefs.model) }}<template v-if="prefs.effort"> · {{ prefs.effort }}</template><template v-if="account">
        · {{ accountLabel(account) }}</template></button></h2>
    <div v-if="busy" class="busy ag-mono">⏳ {{ busy }}</div>
    <div v-if="lines.length" class="stat">
      <div v-for="(l, i) in lines" :key="i">{{ l.text }} <span class="ag-mut">{{ l.age }}</span></div>
    </div>
    <Transcript :x="x"/>
    <div v-if="stoppable" class="stopbar"><button class="ag-btn stop" :disabled="stopping" @click="stop">
      <Icon n="stop"/>Stop</button></div>
    <PromptInput v-if="can(mod, 'send')" :key="x.id" :x="x"/>
  </div>
  <p v-else class="ag-mut gone">This agent is no longer listed.</p>
</template>

<style scoped>
.agent { flex: 1; display: flex; flex-direction: column; min-height: 0; padding: .75rem 1.25rem; gap: .5rem; }
h2 { margin: 0; font-size: 1.15rem; display: flex; gap: 10px; align-items: center; }
h2 .t { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
h2 .opts { margin-left: auto; flex: none; border: 1px solid var(--w-rule); border-radius: 10px; padding: 1px 10px;
  background: none; color: var(--w-muted); font: 400 .8rem system-ui, sans-serif; cursor: pointer; }
h2 .opts:hover { color: var(--w-ink); border-color: var(--w-saas); }
.busy { color: var(--w-warn); font-size: .82rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.stat { font-size: .82rem; max-height: 6.5em; overflow: auto; flex: none; }
.stopbar { display: flex; justify-content: flex-end; flex: none; }
.gone { margin: 1rem 1.25rem; }
</style>
