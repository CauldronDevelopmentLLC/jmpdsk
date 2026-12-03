<!-- Remote mode: the message box under a session's log.  Up and Down walk the
     sent prompts; [/] lists the slash commands. -->
<script setup>
import {computed, nextTick, onMounted, onUnmounted, ref, watch} from 'vue'
import {runs, post, notes, queue} from '../lib/store.js'
import {confirm} from '../lib/dialog.js'
import Icon from './Icon.vue'
import OptsPicker from './OptsPicker.vue'

const props = defineProps({x: Object})
const id = props.x.id
const ta = ref(), text = ref(drafts.get(id) || ''), opts = ref({})
const cmdsOpen = ref(false), cmds = ref(null)
const r = computed(() => runs.value[id] || {})
const err = computed(() => notes[id] || '')
const hist = () => JSON.parse(localStorage.getItem('agents-hist:' + id) || '[]')
let hi = hist().length, draft = ''

const grow = () => {
  const t = ta.value
  t.style.height = 'auto'
  t.style.height = t.scrollHeight + 'px'
}
watch(text, v => {
  drafts.set(id, v)
  if (v) notes[id] = ''
  nextTick(grow)
})
onMounted(grow)

function key(e) {
  if (e.key === 'Escape') cmdsOpen.value = false
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {e.preventDefault(); return send()}
  const h = hist(), t = ta.value, n = text.value.length, s = t.selectionStart, f = t.selectionEnd
  let v
  if (e.key === 'ArrowUp' && !s && !f && 0 < hi) {
    if (hi === h.length) draft = text.value
    v = h[--hi]
  } else if (e.key === 'ArrowDown' && s === n && f === n && hi < h.length)
    v = ++hi === h.length ? draft : h[hi]
  else return
  e.preventDefault()
  text.value = v
  if (e.key === 'ArrowUp') nextTick(() => t.setSelectionRange(0, 0))
}

async function send(force) {
  const prompt = text.value.trim()
  if (!prompt) return
  if (r.value.running) {
    queue(id, prompt, opts.value)
    return text.value = ''
  }
  const res = await post('send', {id, prompt, ...opts.value, force})
  if (res.warn === 'recent') return await confirm('This session was active in the last ' +
    '3 minutes. It may be open in VS Code; messages can mix. Send anyway?', 'Send') && send(true)
  if (res.error) return notes[id] = res.error
  const h = hist().filter(p => p !== prompt).concat(prompt).slice(-100)
  localStorage.setItem('agents-hist:' + id, JSON.stringify(h))
  text.value = draft = ''
  hi = h.length
}

const stop = () => post('stop', {id}).then(res => res.error && (notes[id] = res.error))

async function toggleCmds() {
  cmdsOpen.value = !cmdsOpen.value
  if (!cmdsOpen.value) return
  const cwd = props.x.cwd
  cmds.value = null
  const list = await (commands[cwd] ||= fetch('/_remote/commands?cwd=' + encodeURIComponent(cwd))
    .then(r => r.ok ? r.json() : {error: `${r.status} ${r.statusText}`}).catch(e => ({error: e.message})))
  if (list.error) delete commands[cwd]
  cmds.value = list
}

function insert(name) {
  const t = ta.value
  t.setRangeText(`/${name} `, t.selectionStart, t.selectionEnd, 'end')
  text.value = t.value
  cmdsOpen.value = false
  t.focus()
}

const away = e => e.target.closest('.cmds, .cmdbtn') || (cmdsOpen.value = false)
onMounted(() => addEventListener('click', away))
onUnmounted(() => removeEventListener('click', away))
</script>

<script>
const drafts = new Map()  // per session, across tabs
const commands = {}       // cwd -> promise of the slash command list
</script>

<template>
  <div class="in">
    <div v-if="cmdsOpen" class="cmds">
      <p v-if="!cmds" class="ag-mut">Loading…</p>
      <p v-else-if="cmds.error" class="ag-msg err">{{ cmds.error }}</p>
      <p v-else-if="!cmds.length" class="ag-mut">No commands.</p>
      <template v-else>
        <button v-for="m in cmds" :key="m.name" @click="insert(m.name)">
          <b>/{{ m.name }}</b> <span class="ag-mut">{{ m.hint }}</span>
          <div v-if="m.description" class="ag-od">{{ m.description }}</div>
        </button>
      </template>
    </div>
    <textarea ref="ta" v-model="text" rows="1" placeholder="Message: Enter sends, Shift+Enter adds a line"
      @keydown="key"></textarea>
    <div class="bar">
      <button class="ag-icon cmdbtn" title="Slash commands" @click="toggleCmds"><Icon n="cmd"/></button>
      <OptsPicker v-model="opts" :model="x.model"/>
      <span class="run" :class="{err}" :data-s="r.running && !err ? 'run' : ''">
        {{ err || (r.running ? r.stopping ? 'Stopping…' : 'Running…' : '') }}</span>
      <button v-if="r.running" class="ag-btn stop" :disabled="r.stopping" @click="stop">Stop</button>
      <button v-else class="ag-btn pri" @click="send()">Send</button>
    </div>
  </div>
</template>

<style scoped>
.in { position: relative; display: flex; flex-direction: column; gap: 6px; padding: 6px 8px;
  border: 1px solid var(--w-rule); border-radius: 6px; flex: none; }
.in:focus-within { border-color: var(--w-saas); }
textarea { resize: none; border: 0; outline: 0; padding: 2px; background: none; color: inherit;
  font: inherit; font-size: .9rem; max-height: 40vh; overflow: auto; }
.bar { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.run { margin-left: auto; font-size: .82rem; color: var(--w-muted); }
.run.err { color: var(--w-sbx); }
.run[data-s=run]::before { content: ""; display: inline-block; width: 8px; height: 8px; margin-right: 6px;
  border-radius: 50%; background: var(--w-saas); animation: pulse .8s infinite alternate; }
@keyframes pulse { to { opacity: .2; } }
.cmds { position: absolute; bottom: 100%; left: 0; margin-bottom: 4px; width: min(36rem, 100%);
  max-height: 50vh; overflow: auto; z-index: 5; background: var(--w-surface);
  border: 1px solid var(--w-rule); border-radius: 6px; box-shadow: 0 4px 16px rgb(0 0 0 / .25); }
.cmds button { display: block; width: 100%; padding: 4px 10px; border: 0; background: none;
  color: inherit; font: inherit; font-size: .85rem; text-align: left; cursor: pointer; }
.cmds button:hover { background: color-mix(in srgb, var(--w-saas) 14%, transparent); }
.cmds p { margin: 6px 10px; }
</style>
