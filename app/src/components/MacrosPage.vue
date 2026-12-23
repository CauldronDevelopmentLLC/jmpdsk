<!-- The message box's macro buttons: each with its message, icon and color,
     edited in place; a new one.  Drag to reorder.  Each change saves itself. -->
<script setup>
import {computed, ref, shallowRef} from 'vue'
import {send, settings} from '../lib/store.js'
import Icon from './Icon.vue'
import LucideIcon from './LucideIcon.vue'

const SHOWN = 160  // icons at once
const macros = computed(() => settings.value.macros)
const ed = ref(null), f = ref({}), del = ref(null)  // indexes: the macro edited (-1 a new one), the one to delete
const from = ref(null), to = ref(null)  // indexes: the macro dragged, the one it is over, whose place it takes
const err = ref(''), busy = ref(false), find = ref('')
const tags = shallowRef({})  // icon -> its search words
import('../icons/lucide/tags.json').then(m => tags.value = m.default)
const found = computed(() => {
  const q = find.value.trim().toLowerCase(), l = Object.keys(tags.value)
  // Its name, names that start with it, that contain it, then search words
  const rank = n => n === q ? 0 : n.startsWith(q) ? 1 : n.includes(q) ? 2 : tags.value[n].some(t => t.includes(q)) ? 3 : 4
  return !q ? l : l.filter(n => rank(n) < 4).sort((a, b) => rank(a) - rank(b))
})

function edit(i) {
  ed.value = i
  f.value = {text: '', icon: 'play', color: '#6ea2f2', ...macros.value[i]}
  err.value = find.value = ''
  del.value = null
}
async function save(l) {
  busy.value = true
  const r = await send('/_settings', {macros: l})
  busy.value = false
  err.value = r.error || ''
  if (r.error) return
  settings.value = r
  ed.value = del.value = null
}
function put() {
  const m = {...f.value, text: f.value.text.trim()}
  if (m.text) save(ed.value < 0 ? [...macros.value, m] : macros.value.map((o, i) => i === ed.value ? m : o))
}
function dragStart(e, i) {
  e.dataTransfer.setData('text/plain', macros.value[i].text)  // Firefox needs data
  e.dataTransfer.effectAllowed = 'move'
  from.value = i
  del.value = null
}
const dragEnd = () => from.value = to.value = null
function drop(i) {
  const l = [...macros.value]
  l.splice(i, 0, ...l.splice(from.value, 1))
  if (i !== from.value) save(l)
  dragEnd()
}
</script>

<template>
  <div class="macros">
    <p class="head"><span class="ag-mut">Buttons in the message box that send a message.</span>
      <button v-if="ed !== -1" class="ag-btn" @click="edit(-1)"><Icon n="add"/>New macro</button></p>
    <p v-if="err" class="ag-msg err">{{ err }}</p>
    <div class="rows">
      <template v-for="[i, m] in [...ed === -1 ? [[-1]] : [], ...macros.entries()]" :key="i">
        <form v-if="ed === i" class="ed" @submit.prevent="put" @keydown.esc.stop.prevent="ed = null">
          <label>Message<textarea v-model="f.text" rows="3" required @vue:mounted="$event.el.focus()"></textarea></label>
          <div class="look">
            <label>Color<input v-model="f.color" type="color"></label>
            <label class="find">Icon<input v-model="find" type="search" placeholder="Search icons" @keydown.enter.prevent></label>
            <span :style="{color: f.color}" :title="f.icon"><LucideIcon :n="f.icon"/></span>
          </div>
          <div class="icons" :style="{color: f.color}">
            <button v-for="n in found.slice(0, SHOWN)" :key="n" type="button" :class="{on: n === f.icon}" :title="n"
              @click="f.icon = n"><LucideIcon :n="n"/></button>
          </div>
          <span class="btns"><span v-if="found.length > SHOWN" class="ag-mut">{{ found.length - SHOWN }} more: search to find them</span>
            <button type="button" class="ag-btn" @click="ed = null"><Icon n="x"/>Cancel</button>
            <button class="ag-btn pri" :disabled="busy"><Icon :n="i < 0 ? 'add' : 'check'"/>{{ i < 0 ? 'Create' : 'Save' }}</button></span>
        </form>
        <div v-else class="row" :class="{drag: from === i, before: to === i && i < from, after: to === i && i > from}"
            :draggable="ed === null" @dragstart="dragStart($event, i)" @dragend="dragEnd"
            @dragover="from !== null && ($event.preventDefault(), to = i)" @drop.prevent="drop(i)">
          <span :style="{color: m.color}"><LucideIcon :n="m.icon"/></span>
          <span class="text" :title="m.text">{{ m.text }}</span>
          <span v-if="del === i" class="btns">Delete it?
            <button class="ag-btn" @click="del = null"><Icon n="x"/>Cancel</button>
            <button class="ag-btn stop" :disabled="busy" @click="save(macros.filter((_, k) => k !== i))"><Icon n="trash"/>Delete</button></span>
          <span v-else-if="ed === null" class="btns"><button class="ag-btn" @click="edit(i)"><Icon n="edit"/>Edit</button>
            <button class="ag-btn" @click="del = i"><Icon n="trash"/>Delete</button></span>
        </div>
      </template>
      <p v-if="!macros.length && ed === null" class="ag-mut">No macros.</p>
    </div>
  </div>
</template>

<style scoped>
.macros { display: flex; flex-direction: column; gap: 10px; }
.head { display: flex; justify-content: space-between; align-items: center; font-size: .85rem; }
.rows { border: 1px solid var(--w-rule); border-radius: 6px; max-height: 65vh; overflow: auto; }
.rows > p { padding: 1rem; }
.row { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; gap: 10px; align-items: center;
  padding: 8px 12px; font-size: .85rem; }
.rows > * + * { border-top: 1px solid var(--w-rule); }
.row[draggable=true] { cursor: grab; }
.drag { opacity: .4; }
.before { box-shadow: inset 0 2px var(--w-saas); }
.after { box-shadow: inset 0 -2px var(--w-saas); }
.text { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ed { display: flex; flex-direction: column; gap: 10px; padding: 12px; background: var(--w-sunk); }
.look { display: flex; gap: 10px; align-items: end; }
.look > span { padding-bottom: 4px; }
.look input { height: 28px; box-sizing: border-box; }
.look input[type=color] { width: 3rem; padding: 0 2px; }
.find { flex: 1; }
.icons { display: grid; grid-template-columns: repeat(auto-fill, 28px); gap: 2px; height: 11rem; overflow: auto; align-content: start; }
.icons button { width: 28px; height: 28px; padding: 0; border: 1px solid transparent; border-radius: 4px; background: none;
  color: inherit; cursor: pointer; }
.icons button:hover { background: color-mix(in srgb, currentColor 12%, transparent); }
.icons .on { border-color: currentColor; }
.btns { display: flex; gap: 6px; align-items: center; justify-content: flex-end; }
.btns > .ag-mut { margin-right: auto; font-size: .82rem; }
</style>
