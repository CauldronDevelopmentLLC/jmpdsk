<!-- The message box under a session's log.  Up and Down walk the
     sent prompts; [/] lists the slash commands; typing "/" completes them;
     typing "#" searches issues and inserts a ref, "@" files and inserts a path.
     A macro button sends its message; what is typed stays. -->
<script setup>
import {computed, nextTick, onMounted, onUnmounted, ref, watch} from 'vue'
import {runs, post, notes, can, settings} from '../lib/store.js'
import {confirm} from '../lib/dialog.js'
import Icon from './Icon.vue'
import LucideIcon from './LucideIcon.vue'
import {optsOf, accountOf} from '../lib/prefs.js'
import {openDialog} from '../lib/dialog.js'
import SettingsDialog from './SettingsDialog.vue'
import PickList from './PickList.vue'
import {usePicker, issueSource, fileSource} from '../lib/picker.js'

const props = defineProps({x: Object})
const id = props.x.id, mod = props.x.agent
const ta = ref(), text = ref(drafts.get(id) || '')
const cmdsOpen = ref(false), cmds = ref(null)
const r = computed(() => runs.value[id] || {})
const err = computed(() => notes[id] || '')
const hist = () => JSON.parse(localStorage.getItem('agents-hist:' + id) || '[]')
let hi = hist().length, draft = ''
const HIST_MAX = 10000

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
  if (e.key !== 'ArrowUp' && e.key !== 'ArrowDown') return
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

// True when sent
async function submit(prompt, force) {
  const res = await post('send', {id, prompt, ...optsOf(props.x), force})
  if (res.warn === 'recent') return await confirm('This session was active in the last ' +
    '3 minutes. It may be open in VS Code; messages can mix. Send anyway?', 'Send') && submit(prompt, true)
  notes[id] = res.error || ''
  return !res.error
}

async function send() {
  const prompt = text.value.trim()
  if (!prompt || !await submit(prompt)) return
  const used = prompt.match(/^\/([\w:-]+)/)?.[1]
  if (used) localStorage.setItem(RECENT, JSON.stringify([used, ...recent().filter(n => n !== used)].slice(0, 5)))
  // Long pastes stay out: the history is parsed on each Up or Down
  const h = hist().filter(p => p !== prompt).concat(prompt.length <= HIST_MAX ? [prompt] : []).slice(-100)
  localStorage.setItem('agents-hist:' + id, JSON.stringify(h))
  text.value = draft = ''
  hi = h.length
}

const stop = () => post('stop', {id}).then(res => res.error && (notes[id] = res.error))

async function loadCmds() {
  const k = mod + ':' + props.x.cwd
  const list = await (commands[k] ||= fetch(`/_remote/commands?agent=${mod}&cwd=` + encodeURIComponent(props.x.cwd))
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
const slash = {re: /(?<=^|\n)\/([\w:-]*)$/, async find(q) {
  if (!can(mod, 'commands')) return []
  if (!Array.isArray(cmds.value)) await loadCmds()
  if (!Array.isArray(cmds.value)) return []
  q = q.toLowerCase()
  const r = recent(), rank = m => {
    const i = r.indexOf(m.name)
    return (m.name.toLowerCase().startsWith(q) ? 0 : 2) + (i < 0 ? 1 : i / 10)
  }
  return cmds.value.filter(m => m.name.toLowerCase().includes(q))
    .sort((a, b) => rank(a) - rank(b) || a.name.localeCompare(b.name)).slice(0, 12)
    .map(m => ({key: m.name, b: '/' + m.name, m: m.hint, d: m.description, ins: `/${m.name} `}))
}}
const pk = usePicker(text, ta, [slash, issueSource(props.x.repo), fileSource(props.x.repo)])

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
export const setDraft = (id, text) => drafts.set(id, text)
const commands = {}       // agent:cwd -> promise of the slash command list
const RECENT = 'jmpdsk-recent-cmds'  // last 5 slash commands sent, newest first
</script>

<template>
  <div class="in">
    <div v-if="cmdsOpen" class="ag-pop cmds">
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
    <PickList :p="pk"/>
    <textarea ref="ta" v-model="text" rows="1" placeholder="Message: Enter sends, Shift+Enter adds a line"
      @keydown="key"></textarea>
    <div class="bar">
      <button v-if="can(mod, 'commands')" class="ag-icon cmdbtn" title="Slash commands" @click="toggleCmds">
        <Icon n="cmd"/></button>
      <button v-if="can(mod, 'models')" class="ag-icon" title="Model, effort and permissions"
        @click="openDialog(SettingsDialog, {agent: mod, model: x.model, id, account: accountOf(x), opts: optsOf(x)})"><Icon n="settings"/></button>
      <span v-if="settings.macros.length" class="sep"></span>
      <button v-for="(m, i) in settings.macros" :key="i" class="ag-icon" :style="{color: m.color}" :title="m.text"
        @click="submit(m.text)"><LucideIcon :n="m.icon"/></button>
      <span class="run" :class="{err}" :data-s="r.running && !err ? 'run' : ''">
        {{ err || (r.running ? r.stopping ? 'Stopping…' : 'Running…' : '') }}</span>
      <button v-if="r.running && can(mod, 'stop')" class="ag-btn stop" :disabled="r.stopping" @click="stop"><Icon n="stop"/>Stop</button>
      <button class="ag-btn pri" @click="send()"><Icon n="send"/>Send</button>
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
.sep { width: 1px; height: 18px; background: var(--w-rule); }
.run { margin-left: auto; font-size: .82rem; color: var(--w-muted); }
.run.err { color: var(--w-sbx); }
.run[data-s=run]::before { content: ""; display: inline-block; width: 8px; height: 8px; margin-right: 6px;
  border-radius: 50%; background: var(--w-saas); animation: pulse .8s infinite alternate; }
@keyframes pulse { to { opacity: .2; } }
.cmds p { margin: 6px 10px; }
.cmds .cmdh { font-size: .72rem; text-transform: uppercase; letter-spacing: .05em; color: var(--w-muted); }
</style>
