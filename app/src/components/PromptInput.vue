<!-- Remote mode: the message box under a session's log.  Up and Down walk the
     sent prompts; [/] lists the slash commands; typing "/" completes them. -->
<script setup>
import {computed, nextTick, onMounted, onUnmounted, ref, watch} from 'vue'
import {runs, post, notes, can} from '../lib/store.js'
import {confirm} from '../lib/dialog.js'
import Icon from './Icon.vue'
import {prefsOf, accountOf} from '../lib/prefs.js'
import {openDialog} from '../lib/dialog.js'
import SettingsDialog from './SettingsDialog.vue'

const props = defineProps({x: Object})
const id = props.x.id, mod = props.x.module
const ta = ref(), text = ref(drafts.get(id) || '')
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
  const m = matches.value
  if (m.length) {  // the completion list takes the arrow, Tab, Enter and Escape keys
    const k = {ArrowDown: 1, ArrowUp: -1}[e.key]
    if (k) {e.preventDefault(); return acSel.value = (acSel.value + k + m.length) % m.length}
    if (e.key === 'Tab' || (e.key === 'Enter' && !e.shiftKey)) {
      e.preventDefault()
      return complete(m[acSel.value].name)
    }
    if (e.key === 'Escape') return acOff.value = true
  }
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
  const res = await post('send', {id, prompt, ...prefsOf(mod), force})
  if (res.warn === 'recent') return await confirm('This session was active in the last ' +
    '3 minutes. It may be open in VS Code; messages can mix. Send anyway?', 'Send') && send(true)
  if (res.error) return notes[id] = res.error
  const used = prompt.match(/^\/([\w:-]+)/)?.[1]
  if (used) localStorage.setItem(RECENT, JSON.stringify([used, ...recent().filter(n => n !== used)].slice(0, 5)))
  const h = hist().filter(p => p !== prompt).concat(prompt).slice(-100)
  localStorage.setItem('agents-hist:' + id, JSON.stringify(h))
  text.value = draft = ''
  hi = h.length
}

const stop = () => post('stop', {id}).then(res => res.error && (notes[id] = res.error))

async function loadCmds() {
  const k = mod + ':' + props.x.cwd
  const list = await (commands[k] ||= fetch(`/_remote/commands?module=${mod}&cwd=` + encodeURIComponent(props.x.cwd))
    .then(r => r.ok ? r.json() : {error: `${r.status} ${r.statusText}`}).catch(e => ({error: e.message})))
  if (list.error) delete commands[k]
  cmds.value = list
}

async function toggleCmds() {
  cmdsOpen.value = !cmdsOpen.value
  if (!cmdsOpen.value) return
  cmds.value = null
  loadCmds()
}

// Typing "/name" at the start of a line (no space yet) completes: names starting with what was
// typed, recent ones first, then names that contain it
const caret = ref(0)
const lineStart = () => text.value.lastIndexOf('\n', caret.value - 1) + 1
const typed = computed(() => text.value.slice(lineStart(), caret.value).match(/^\/([\w:-]*)$/)?.[1])
const track = () => caret.value = ta.value.selectionEnd
const acSel = ref(0), acOff = ref(false)
watch(typed, v => {
  acSel.value = 0
  acOff.value = false
  if (v !== undefined && !Array.isArray(cmds.value) && can(mod, 'commands')) loadCmds()
})
const matches = computed(() => {
  const q = typed.value?.toLowerCase()
  if (q === undefined || acOff.value || !Array.isArray(cmds.value)) return []
  const r = recent(), rank = m => {
    const i = r.indexOf(m.name)
    return (m.name.toLowerCase().startsWith(q) ? 0 : 2) + (i < 0 ? 1 : i / 10)
  }
  return cmds.value.filter(m => m.name.toLowerCase().includes(q))
    .sort((a, b) => rank(a) - rank(b) || a.name.localeCompare(b.name)).slice(0, 12)
})
function complete(name) {
  const a = lineStart(), b = caret.value, at = a + name.length + 2
  text.value = text.value.slice(0, a) + `/${name} ` + text.value.slice(b)
  nextTick(() => {ta.value.focus(); ta.value.setSelectionRange(at, at); track()})
}

// The five most recently used commands first, then all of them by name
const recent = () => JSON.parse(localStorage.getItem(RECENT) || localStorage.getItem('jmpdesk-recent-cmds') || '[]')
const cmdList = computed(() => {
  if (!Array.isArray(cmds.value)) return {top: [], all: []}
  const all = [...cmds.value].sort((a, b) => a.name.localeCompare(b.name))
  const top = recent().map(n => all.find(m => m.name === n)).filter(Boolean)
  return {top, all}
})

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
const commands = {}       // module:cwd -> promise of the slash command list
const RECENT = 'jmpdsk-recent-cmds'  // last 5 slash commands sent, newest first
</script>

<template>
  <div class="in">
    <div v-if="cmdsOpen" class="cmds">
      <p v-if="!cmds" class="ag-mut">Loading…</p>
      <p v-else-if="cmds.error" class="ag-msg err">{{ cmds.error }}</p>
      <p v-else-if="!cmds.length" class="ag-mut">No commands.</p>
      <template v-else>
        <template v-for="(group, g) in [cmdList.top, cmdList.all]" :key="g">
          <p v-if="g === 0 && group.length" class="cmdh">Recent</p>
          <p v-if="g === 1 && cmdList.top.length" class="cmdh">All</p>
          <button v-for="m in group" :key="m.name" @click="insert(m.name)">
            <b>/{{ m.name }}</b> <span class="ag-mut">{{ m.hint }}</span>
            <div v-if="m.description" class="ag-od">{{ m.description }}</div>
          </button>
        </template>
      </template>
    </div>
    <div v-if="matches.length" class="cmds ac">
      <button v-for="(m, i) in matches" :key="m.name" :class="{sel: i === acSel}"
          @mousedown.prevent="complete(m.name)" @mousemove="acSel = i">
        <b>/{{ m.name }}</b> <span class="ag-mut">{{ m.hint }}</span>
        <div v-if="m.description" class="ag-od">{{ m.description }}</div>
      </button>
    </div>
    <textarea ref="ta" v-model="text" rows="1" placeholder="Message: Enter sends, Shift+Enter adds a line"
      @keydown="key" @input="track" @keyup="track" @click="track"></textarea>
    <div class="bar">
      <button v-if="can(mod, 'commands')" class="ag-icon cmdbtn" title="Slash commands" @click="toggleCmds">
        <Icon n="cmd"/></button>
      <button v-if="can(mod, 'models')" class="ag-icon" title="Model, effort and permissions"
        @click="openDialog(SettingsDialog, {module: mod, model: x.model, id, account: accountOf(x)})"><Icon n="settings"/></button>
      <span class="run" :class="{err}" :data-s="r.running && !err ? 'run' : ''">
        {{ err || (r.running ? r.stopping ? 'Stopping…' : 'Running…' : '') }}</span>
      <button v-if="r.running && can(mod, 'stop')" class="ag-btn stop" :disabled="r.stopping" @click="stop">Stop</button>
      <button class="ag-btn pri" @click="send()">Send</button>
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
.cmds button:hover, .cmds.ac button.sel { background: color-mix(in srgb, var(--w-saas) 14%, transparent); }
.cmds.ac button:hover:not(.sel) { background: none; }
.cmds p { margin: 6px 10px; }
.cmds .cmdh { font-size: .72rem; text-transform: uppercase; letter-spacing: .05em; color: var(--w-muted); }
</style>
