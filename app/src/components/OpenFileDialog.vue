<!-- Open any file by its path: absolute, ~/ or from the workspace's folder,
     completed from the server (/_files/complete).  Up and Down pick a name, Tab
     or Enter takes it; Enter on a file opens it.  Answers its URL. -->
<script setup>
import {nextTick, ref, watch} from 'vue'
import Icon from './Icon.vue'

const emit = defineEmits(['done'])
const path = ref(''), names = ref([]), url = ref(null), sel = ref(0), box = ref(), list = ref()
let last
const look = p => last = fetch('/_files/complete?' + new URLSearchParams({path: p})).then(r => r.json())
  .catch(() => ({names: [], url: null})).then(r => {
    if (p !== path.value) return
    names.value = r.names
    url.value = r.url
    sel.value = 0
  })
watch(path, look, {immediate: true})
watch(sel, i => list.value?.children[i]?.scrollIntoView({block: 'nearest'}), {flush: 'post'})

const move = d => sel.value = (sel.value + d + names.value.length) % (names.value.length || 1)
// Take name n: a folder lists its names next
function take(n) {
  if (n) path.value = path.value.slice(0, path.value.lastIndexOf('/') + 1) + n
  box.value.focus()
}
async function open(n) {
  await last  // the names for what is typed now
  take(n || names.value[sel.value])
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
      @keydown.tab.exact.prevent="take(names[sel])">
    <div ref="list" class="list">
      <button v-for="(n, i) in names" :key="n" type="button" tabindex="-1" :class="{sel: i === sel}"
        @mousemove="sel = i" @click="open(n)"><Icon :n="n.endsWith('/') ? 'folder' : 'file'"/>{{ n }}</button>
      <p v-if="path && !names.length" class="ag-mut">No such file.</p>
    </div>
    <div class="ag-btns">
      <button type="button" class="ag-btn" @click="emit('done')"><Icon n="x"/>Cancel</button>
      <button class="ag-btn pri" :disabled="!url && !names.length"><Icon n="check"/>Open</button>
    </div>
  </form>
</template>

<style scoped>
.ag-form { width: min(90vw, 40rem); box-sizing: border-box; }
.list { height: 16rem; overflow: auto; }
.list button { display: flex; gap: 8px; align-items: center; width: 100%; padding: 3px 8px; border: 0; background: none;
  color: var(--w-ink); font: inherit; font-size: .85rem; text-align: left; cursor: pointer; }
.list button.sel { background: color-mix(in srgb, var(--w-saas) 14%, transparent); }
.list p { padding: 3px 8px; }
</style>
