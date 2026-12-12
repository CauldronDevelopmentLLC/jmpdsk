<!-- Everything waiting on the owner, across sessions: approvals to allow or
     deny here, questions and terminal prompts to open in their tab -->
<script setup>
import {reactive} from 'vue'
import {waiting, now, answer, openAsk} from '../lib/store.js'
import {ago, shell} from '../lib/format.js'
import Icon from './Icon.vue'

const emit = defineEmits(['done'])
const reason = reactive({}), msg = reactive({}), busy = reactive({})
const open = w => {openAsk(w); emit('done')}

async function reply(w, body) {
  busy[w.id] = true
  const r = await answer({id: w.id, ...body})
  if (r.error) {msg[w.id] = r.error; busy[w.id] = false}
}
</script>

<template>
  <div class="waiting">
    <h3>Waiting on you</h3>
    <p v-if="!waiting.length" class="ag-mut">Nothing waits on you.</p>
    <section v-for="w in waiting" :key="w.id" class="w">
      <div class="who"><a href="#" title="Open its log" @click.prevent="open(w)">{{ w.who }}</a>
        <span v-if="w.target !== w.sid" class="ag-mut">{{ w.sd }}</span>
        <span class="ag-mut age">{{ (now, ago(w.time)) }}</span></div>
      <div class="ag-mono what">{{ w.tool ? w.text : 'In its terminal: ' + w.text }}</div>
      <pre v-if="w.tool === 'Bash' && w.input.command" class="ag-sh" v-html="shell(w.input.command)"></pre>
      <div v-else-if="w.input?.file_path || w.input?.notebook_path" class="ag-mono path">
        {{ w.input.file_path || w.input.notebook_path }}</div>
      <div class="ag-btns"><span class="ag-mut">{{ msg[w.id] }}</span>
        <template v-if="w.tool && w.tool !== 'AskUserQuestion'">
          <input v-model="reason[w.id]" class="reason" placeholder="Reason to deny (optional)">
          <button class="ag-btn" :disabled="busy[w.id]"
            @click="reply(w, {deny: true, message: (reason[w.id] || '').trim()})"><Icon n="deny"/>Deny</button>
          <button class="ag-btn pri" :disabled="busy[w.id]" @click="reply(w, {})"><Icon n="check"/>Allow</button>
        </template>
        <button v-else class="ag-btn pri" @click="open(w)"><Icon :n="w.tool ? 'reply' : 'next'"/>{{ w.tool ? 'Answer' : 'Open' }}</button>
      </div>
    </section>
  </div>
</template>

<style scoped>
.waiting { padding: 1rem 1.5rem 1.25rem; width: min(90vw, 44rem); }
.w { padding: .6rem 0; border-top: 1px solid var(--w-rule); }
.who { display: flex; gap: 10px; align-items: baseline; font-weight: 600; }
.who a { color: var(--w-saas); }
.who .ag-mut { font-weight: 400; font-size: .85rem; }
.age { margin-left: auto; }
.what { margin: 2px 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
pre, .path { margin: 4px 0; padding: 4px 6px; border-radius: 3px; background: var(--w-sunk); font-size: .78rem; }
pre { white-space: pre-wrap; word-break: break-word; max-height: 12em; overflow: auto; }
.ag-btns { margin-top: 6px; }
.reason { flex: 0 1 16rem; }
</style>
