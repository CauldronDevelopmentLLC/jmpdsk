<!-- A text file with line numbers, highlighted (lib/highlight.js) unless big;
     only its start when huge.  Click a line number to select it, Shift-click
     for a range: emits lines [a, b].  Selected lines are marked and scrolled
     to.  Fetched again when the file changes. -->
<script setup>
import {nextTick, ref, watch} from 'vue'
import {changed} from '../lib/store.js'
import {highlight, plain} from '../lib/highlight.js'
import BinaryView from './BinaryView.vue'

const props = defineProps({url: String, path: String, lines: Array})
const emit = defineEmits(['lines'])
const HEAD = 2e6, HIGHLIGHT = 5e5  // bytes shown, characters highlighted
const el = ref(), html = ref(''), binary = ref(false), note = ref('')

async function load() {
  const r = await fetch(props.url + '?head=' + HEAD)
  if (!r.ok) return note.value = `${r.status} ${r.statusText}`
  const size = +r.headers.get('X-File-Size'), t = (await r.text()).replace(/\n$/, '')
  if ((binary.value = t.slice(0, 8192).includes('\0'))) return
  note.value = size > HEAD ? `The first ${HEAD / 1e6} MB of ${(size / 1e6).toFixed(1)} MB.` :
    t.length > HIGHLIGHT ? 'Too big to highlight.' : ''
  html.value = t.length > HIGHLIGHT ? plain(t) : await highlight(t, props.path)
  await nextTick()
  mark(true)
}
load()
watch(changed, paths => paths.includes(decodeURIComponent(props.url)) && load())

// Mark the selected lines; scroll to them if asked and not in view
function mark(scroll) {
  const ls = el.value?.querySelectorAll('.line') || [], [a, b] = props.lines || []
  ls.forEach((l, i) => l.classList.toggle('hl', i + 1 >= a && i + 1 <= b))
  const f = ls[a - 1], r = f?.getBoundingClientRect(), v = el.value?.getBoundingClientRect()
  if (scroll && r && (r.top < v.top || r.bottom > v.bottom)) f.scrollIntoView({block: 'center'})
}
watch(() => props.lines, () => mark(true))

let anchor
function click(e) {
  const l = +e.target.closest('.ln')?.dataset.l
  if (!l) return
  const a = e.shiftKey && anchor ? anchor : anchor = l
  emit('lines', [Math.min(a, l), Math.max(a, l)])
}
</script>

<template>
  <BinaryView v-if="binary" :url="url"/>
  <div v-else ref="el" class="code" @click="click">
    <p v-if="note" class="ag-mut note">{{ note }} <a :href="url" target="_blank">Raw file</a></p>
    <div v-html="html"></div>
  </div>
</template>

<style scoped>
.code { flex: 1; overflow: auto; background: var(--w-surface); }
.note { margin: .5rem 1rem; font-size: .85rem; }
.code :deep(pre) { margin: 0; padding: .4rem 0 2rem; font: .82rem/1.5 ui-monospace, monospace; tab-size: 4;
  background: none !important; }
.code :deep(pre:focus) { outline: 0; }
.code :deep(.line) { display: inline-block; min-width: 100%; box-sizing: border-box; padding-right: 1rem; }
.code :deep(.line.hl) { background: color-mix(in srgb, var(--w-warn) 18%, transparent); }
.code :deep(.ln) { display: inline-block; width: 4.5em; margin-right: 1em; padding-right: .5em;
  box-sizing: border-box; text-align: right; color: var(--w-muted); opacity: .7; cursor: pointer; user-select: none; }
.code :deep(.ln)::before { content: attr(data-l); }
.code :deep(.ln:hover) { opacity: 1; color: var(--w-ink); }
.code :deep(.hl .ln) { opacity: 1; color: var(--w-ink); }
</style>
