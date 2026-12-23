<!-- Open any file by its path: absolute, ~/ or from the workspace's folder,
     completed from the server (/_files/complete).  It starts in that folder; a
     path typed or pasted after it, from / or ~/, replaces it.  A click, or Up
     and Down then Tab or Enter, takes a name, .. the parent folder; a file
     opens.  Only the keys and typing select, not the pointer passing by on its
     way to Open.  Answers the file's URL. -->
<script setup>
import {computed, nextTick, ref, watch} from 'vue'
import {workspace} from '../lib/store.js'
import Icon from './Icon.vue'

const emit = defineEmits(['done'])
const path = ref(workspace.value.folder + '/'), names = ref([]), url = ref(null), box = ref(), list = ref()
const up = ref(null)  // the folder above the one listed; null at /
const rows = computed(() => [...up.value ? ['..'] : [], ...names.value])
const sel = ref(null)  // of rows; null in a folder until picked
let last
const look = p => last = fetch('/_files/complete?' + new URLSearchParams({path: p})).then(r => r.json())
  .catch(() => ({names: [], url: null, up: null})).then(r => {
    if (p !== path.value) return
    names.value = r.names
    url.value = r.url
    up.value = r.up
    sel.value = !p.endsWith('/') && r.names[0] || null
  })
watch(path, p => {
  const root = p.replace(/^.*\/(?=~?\/)/, '')
  root === p ? look(p) : path.value = root
}, {immediate: true})
watch(sel, () => list.value?.querySelector('.sel')?.scrollIntoView({block: 'nearest'}), {flush: 'post'})

function move(d) {
  const l = rows.value
  sel.value = sel.value ? l[(l.indexOf(sel.value) + d + l.length) % l.length] : d > 0 && names.value[0] || l[0]
}
// Take name n, or ..: a folder lists its names next
function take(n) {
  if (n === '..') path.value = up.value
  else if (n) path.value = path.value.slice(0, path.value.lastIndexOf('/') + 1) + n
  box.value.focus()
}
async function open(n) {
  await last  // the names for what is typed now
  take(n || sel.value)
  await nextTick()
  await last
  if (url.value) emit('done', url.value)
}
</script>

<template>
  <form class="ag-form" @submit.prevent="open()">
    <h3>Open file</h3>
    <input ref="box" v-model="path" class="ag-mono" placeholder="/path, ~/path or a path in the workspace" autofocus
      spellcheck="false" autocomplete="off" @keydown.down.prevent="move(1)" @keydown.up.prevent="move(-1)"
      @keydown.tab.exact.prevent="take(sel)">
    <div ref="list" class="list">
      <!-- A double click's second click would land in the next folder's list -->
      <button v-for="n in rows" :key="n" type="button" tabindex="-1" :title="n === '..' ? up : n" :class="{sel: n === sel}"
        @click="$event.detail < 2 && open(n)"><Icon :n="/\/$|^\.\.$/.test(n) ? 'folder' : 'file'"/>{{ n }}</button>
      <p v-if="path && !names.length" class="ag-mut">No such file.</p>
    </div>
    <div class="ag-btns">
      <button type="button" class="ag-btn" @click="emit('done')"><Icon n="x"/>Cancel</button>
      <button class="ag-btn pri" :disabled="!sel && path.endsWith('/')"><Icon n="check"/>Open</button>
    </div>
  </form>
</template>

<style scoped>
.ag-form { width: min(90vw, 40rem); box-sizing: border-box; }
.list { height: 16rem; overflow: auto; }
.list button { display: flex; gap: 8px; align-items: center; width: 100%; padding: 3px 8px; border: 0; background: none;
  color: var(--w-ink); font: inherit; font-size: .85rem; text-align: left; cursor: pointer; }
.list button:hover { background: color-mix(in srgb, var(--w-saas) 6%, transparent); }
.list button.sel { background: color-mix(in srgb, var(--w-saas) 14%, transparent); }
.list p { padding: 3px 8px; }
</style>
