<!-- A repo's labels, like GitHub's Labels page: each with its description,
     edited in place (name, color, description); a new one; a delete asks
     first, here, as the dialog is the only one open.  Each saves itself. -->
<script setup>
import {computed, ref} from 'vue'
import {active, chipStyle, labelsOf, saveLabel} from '../lib/issues.js'
import Icon from './Icon.vue'

const props = defineProps({repo: String})
const emit = defineEmits(['done'])
const labels = computed(() => [...labelsOf(props.repo)].sort((a, b) => a.name.localeCompare(b.name)))
const uses = name => active.value.filter(i => i.repo === props.repo && i.labels.includes(name)).length
// The label edited ('' a new one) and its form; the one to delete
const ed = ref(null), f = ref({}), del = ref(null), err = ref(''), busy = ref(false)
const random = () => Math.floor(Math.random() * 0x1000000).toString(16).padStart(6, '0')
function edit(l) {
  ed.value = l ? l.name : ''
  f.value = {name: l?.name || '', color: '#' + (l?.color || random()).replace(/^#/, ''), description: l?.description || ''}
  err.value = ''
}
async function run(p) {
  busy.value = true
  const r = await p
  busy.value = false
  err.value = r.error || ''
  return !r.error
}
async function save() {
  const d = {name: f.value.name.trim(), color: '#' + f.value.color.replace(/^#/, ''), description: f.value.description.trim()}
  if (ed.value !== d.name && labels.value.some(l => l.name === d.name)) return err.value = 'Label taken: ' + d.name
  if (await run(saveLabel(props.repo, ed.value || d.name, d))) ed.value = null
}
const remove = async () => await run(saveLabel(props.repo, del.value)) && (del.value = null)
</script>

<template>
  <div class="ag-form labels">
    <h3>Labels · {{ repo }}<button v-if="ed !== ''" class="ag-btn" @click="edit()"><Icon n="add"/>New label</button></h3>
    <p v-if="err" class="ag-msg err">{{ err }}</p>
    <div class="rows">
      <template v-for="l in ed === '' ? [null, ...labels] : labels" :key="l?.name ?? ''">
        <form v-if="ed === (l?.name ?? '')" class="row ed" @submit.prevent="save" @keydown.esc.stop="ed = null">
          <span class="lbl" :style="chipStyle({color: f.color})">{{ f.name || 'Label preview' }}</span>
          <label>Name<input v-model="f.name" required autofocus></label>
          <label>Description<input v-model="f.description"></label>
          <label>Color<span class="color"><input v-model="f.color" type="color"><input v-model="f.color" pattern="#?[0-9a-fA-F]{6}"></span></label>
          <span class="btns"><button type="button" class="ag-btn" @click="ed = null"><Icon n="x"/>Cancel</button>
            <button class="ag-btn pri" :disabled="busy"><Icon :n="l ? 'check' : 'add'"/>{{ l ? 'Save' : 'Create' }}</button></span>
        </form>
        <div v-else class="row">
          <span><span class="lbl" :style="chipStyle(l)">{{ l.name }}</span></span>
          <span class="ag-mut">{{ l.description }}</span>
          <span class="ag-mut n">{{ uses(l.name) || '' }}</span>
          <span v-if="del === l.name" class="btns">Delete it{{ uses(l.name) ? `, from ${uses(l.name)} active issues` : '' }}?
            <button class="ag-btn" @click="del = null"><Icon n="x"/>Cancel</button>
            <button class="ag-btn stop" :disabled="busy" @click="remove"><Icon n="trash"/>Delete</button></span>
          <span v-else class="btns"><button class="ag-btn" @click="edit(l)"><Icon n="edit"/>Edit</button>
            <button class="ag-btn" @click="del = l.name"><Icon n="trash"/>Delete</button></span>
        </div>
      </template>
      <p v-if="!labels.length && ed !== ''" class="ag-mut">No labels.</p>
    </div>
    <div class="ag-btns"><button class="ag-btn" @click="emit('done')"><Icon n="x"/>Close</button></div>
  </div>
</template>

<style scoped>
.labels { width: min(90vw, 48rem); }
h3 { display: flex; justify-content: space-between; align-items: center; }
.rows { border: 1px solid var(--w-rule); border-radius: 6px; max-height: 60vh; overflow: auto; }
.rows > p { margin: 0; padding: 1rem; }
.row { display: grid; grid-template-columns: 10rem minmax(0, 1fr) 2rem auto; gap: 10px; align-items: center;
  padding: 8px 12px; border-top: 1px solid var(--w-rule); font-size: .85rem; }
.row:first-child { border-top: 0; }
.row.ed { grid-template-columns: 1fr 1fr; align-items: end; background: var(--w-sunk); }
.row.ed > .lbl { grid-column: 1 / -1; justify-self: start; }
.row.ed > .btns { grid-column: 1 / -1; }
.n { text-align: right; }
.btns { display: flex; gap: 6px; align-items: center; justify-content: flex-end; }
.lbl { display: inline-block; padding: 0 8px; border-radius: 10px; font-size: .75rem; font-weight: 500; line-height: 1.6; }
.color { display: flex; gap: 6px; }
.color input[type=color] { flex: none; width: 2.5rem; padding: 0 2px; }
.color input:last-child { flex: 1; min-width: 0; }
</style>
