<!-- Labels of repo with checkboxes, like GitHub's, under the button the slot
     makes: filtered as typed, a click toggles one (emitted, the caller applies
     it), mixed ones (on some of several issues) half checked.  Escape or a click
     outside closes it.  Edit labels opens the repo's labels. -->
<script setup>
import {computed, nextTick, onBeforeUnmount, ref} from 'vue'
import {chipStyle, editLabels, labelsOf} from '../lib/issues.js'

const props = defineProps({repo: String, checked: {type: Array, default: () => []},
  mixed: {type: Array, default: () => []}, title: String})
const emit = defineEmits(['toggle'])
const open = ref(false), q = ref(''), el = ref(), inp = ref()

// The repo's labels and any checked ones it doesn't define
const items = computed(() => {
  const l = labelsOf(props.repo), names = new Set(l.map(d => d.name))
  return [...l, ...[...props.checked, ...props.mixed].filter(n => !names.has(n)).map(name => ({name}))]
    .filter(d => d.name.toLowerCase().includes(q.value.trim().toLowerCase()))
})
const outside = e => !el.value.contains(e.target) && close()
function toggle() {
  open.value = !open.value
  if (!open.value) return close()
  q.value = ''
  document.addEventListener('mousedown', outside)
  nextTick(() => inp.value.focus())
}
function close() {
  open.value = false
  document.removeEventListener('mousedown', outside)
}
onBeforeUnmount(close)
const edit = () => {close(); editLabels(props.repo)}
</script>

<template>
  <span ref="el" class="lp" @keydown.esc.stop.prevent="close">
    <button type="button" :title="title" @click.stop="toggle"><slot/></button>
    <div v-if="open" class="pop" @click.stop>
      <input ref="inp" v-model="q" placeholder="Filter labels">
      <div class="items">
        <label v-for="d in items" :key="d.name" :title="d.description">
          <input type="checkbox" :checked="checked.includes(d.name)" :indeterminate="mixed.includes(d.name)"
            @change="emit('toggle', d.name, $event.target.checked)">
          <span class="dot" :style="chipStyle(d)"></span><span><b>{{ d.name }}</b>
            <span v-if="d.description" class="ag-mut">{{ d.description }}</span></span></label>
        <p v-if="!items.length" class="ag-mut">No labels match.</p>
      </div>
      <button type="button" class="edit" @click="edit">Edit labels</button>
    </div>
  </span>
</template>

<style scoped>
.lp { position: relative; display: inline-flex; }
.lp > button { display: inline-flex; gap: 4px; align-items: center; padding: 0; border: 0; background: none;
  font: inherit; color: inherit; cursor: pointer; }
.pop { position: absolute; top: 100%; right: 0; z-index: 5; width: 18rem; margin-top: 4px; display: flex;
  flex-direction: column; border: 1px solid var(--w-rule); border-radius: 6px; background: var(--w-surface);
  color: var(--w-ink); font-size: .85rem; font-weight: 400; box-shadow: 0 4px 16px rgb(0 0 0 / .15); }
.pop > input { margin: 8px; }
.items { max-height: 18rem; overflow: auto; border-top: 1px solid var(--w-rule); }
.items label { display: flex; flex-direction: row; gap: 8px; align-items: baseline; padding: 5px 10px;
  font-size: inherit; color: inherit; cursor: pointer; }
.items label:hover { background: color-mix(in srgb, currentColor 6%, transparent); }
.items input { margin: 0; flex: none; }
.items .ag-mut { display: block; font-size: .78rem; }
.items p { margin: 0; padding: 8px 10px; }
.dot { flex: none; width: 12px; height: 12px; border-radius: 50%; align-self: center; }
.edit { padding: 6px 10px; border: 0; border-top: 1px solid var(--w-rule); background: none; font: inherit;
  text-align: left; color: var(--w-saas); cursor: pointer; }
.edit:hover { background: color-mix(in srgb, currentColor 6%, transparent); }
</style>
