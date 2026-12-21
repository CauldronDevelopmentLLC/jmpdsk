<!-- A repo file (item "file:...", lib/files.js) in its
     viewer (lib/viewers.js), else as text.  A page (markdown, HTML) toggles
     to its source, shown when lines are asked for.  Selecting lines puts them
     in the tab's item (alone in a browser tab: in its URL). -->
<script setup>
import {computed, defineAsyncComponent, ref, watch} from 'vue'
import {useCopy} from '../lib/clipboard.js'
import {confirm} from '../lib/dialog.js'
import {fileItem, fileRef, parseItem, unsaved} from '../lib/files.js'
import {tabOf} from '../lib/layout.js'
import {viewerOf} from '../lib/viewers.js'
import CodeView from './CodeView.vue'
import Icon from './Icon.vue'
const EditView = defineAsyncComponent(() => import('./EditView.vue'))  // CodeMirror: only when used

const props = defineProps({item: String})
const f = computed(() => parseItem(props.item)), v = computed(() => viewerOf(f.value.path))
const lines = ref(f.value.lines), source = ref(!!lines.value)
watch(() => f.value.lines, l => {
  lines.value = l
  if (l) source.value = true
})

function select(l) {
  lines.value = l
  const it = fileItem(f.value.repo, f.value.path, l)
  if (location.hash.startsWith('#view=')) return history.replaceState(null, '', '#view=' + encodeURIComponent(it))
  const t = tabOf(props.item)?.[1]
  if (t) t.item = it
}

// Edit: text files, pages' source.  Done asks before dropping unsaved changes.
const editable = computed(() => !v.value.view || v.value.rendered), editing = ref(false), ed = ref()
async function done() {
  if (unsaved.has(f.value.url) && !await confirm('Drop your unsaved changes?', 'Drop')) return
  editing.value = false
}

const {copied, copy: copyIt} = useCopy()
const copy = () => copyIt(fileRef(f.value.repo, f.value.path, lines.value))
</script>

<template>
  <div class="bar">
    <span class="path ag-mono" :title="f.path">{{ f.repo }}/{{ f.path }}<b v-if="lines">:{{ lines[0] }}<template
      v-if="lines[1] > lines[0]">-{{ lines[1] }}</template></b></span>
    <template v-if="editing">
      <button class="ag-btn" :disabled="!unsaved.has(f.url)" title="Save (Ctrl+S)" @click="ed.save()">
        <Icon n="save"/>Save</button>
      <button class="ag-btn" @click="done"><Icon n="check"/>Done</button>
    </template>
    <button v-else-if="editable" class="ag-icon" title="Edit" @click="editing = true"><Icon n="edit"/></button>
    <button v-if="v.rendered && !editing" class="ag-icon" :class="{on: source}" title="Source" @click="source = !source">
      <Icon n="code"/></button>
    <button class="ag-icon" :title="copied ? 'Copied' : 'Copy link: ' + fileRef(f.repo, f.path, lines)" @click="copy">
      <Icon :n="copied ? 'check' : 'link'"/></button>
    <a class="ag-icon" :href="f.url" target="_blank" title="Raw file"><Icon n="popout"/></a>
  </div>
  <EditView v-if="editing" ref="ed" :key="f.url" :url="f.url" :path="f.path" :lines="lines"/>
  <component :is="v.view" v-else-if="v.view && !(v.rendered && source)" :url="f.url + f.hash"/>
  <CodeView v-else :key="f.url" :url="f.url" :path="f.path" :lines="lines" @lines="select"/>
</template>

<style scoped>
.bar { display: flex; gap: 4px; align-items: center; padding: 3px 8px; border-bottom: 1px solid var(--w-rule);
  background: var(--w-surface); }
.path { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--w-muted); }
.path b { color: var(--w-ink); font-weight: 600; }
.bar .ag-btn { padding: 1px 10px; }
.ag-icon.on { color: var(--w-ink); background: color-mix(in srgb, var(--w-saas) 18%, transparent); }
</style>
