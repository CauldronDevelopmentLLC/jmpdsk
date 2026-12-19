<!-- The Files pane: each repo's files as a tree, its folders rendered when
     open; right-click a folder to open it in a tab.  The filter (words of the
     path) lists the matching files instead. -->
<script setup>
import {computed, ref, watch} from 'vue'
import {layout, openItem, popOut, sansLines, toggle} from '../lib/layout.js'
import {dirItem, editRepo, fileItem, lists, loadAll, refresh, removeRepo, repoKeys, wordMatch} from '../lib/files.js'
import {viewerOf} from '../lib/viewers.js'
import TreeHead from './TreeHead.vue'
import Icon from './Icon.vue'
import ContextMenu from './ContextMenu.vue'

defineProps({sel: String})
watch(repoKeys, loadAll, {immediate: true})
watch(() => layout.allFiles, refresh)
const find = ref(''), MAX = 200  // filter hits shown per repo
const repoOpen = r => layout.open['r:' + r] !== false
const menu = ref(null)  // right-click on a repo or folder: {x, y, items}
const openMenu = (e, items) => menu.value = {x: e.clientX, y: e.clientY, items}
const repoItems = r => [['settings', 'Settings…', () => editRepo(r)],
  ['trash', 'Remove from workspace', () => removeRepo(r)]]
const dirItems = (r, x) => [['popout', 'Open', () => openItem(dirItem(r, x.key.slice(0, -1)))]]

// A file list as folders: {dirs: Map of name to folder, files}
function treeOf(files) {
  const root = {dirs: new Map(), files: []}, dir = (d, s) => d.dirs.get(s) || d.dirs.set(s, {dirs: new Map(), files: []}).get(s)
  for (const p of files) p.split('/').slice(0, -1).reduce(dir, root).files.push(p)
  return root
}
const trees = computed(() => Object.fromEntries(Object.entries(lists).map(([r, l]) => [r, treeOf(l.files)])))

// The rows shown: folders first, an open one's rows after it
function walk(r, d, path = '', depth = 0, out = []) {
  for (const [name, s] of [...d.dirs].sort(([a], [b]) => a.localeCompare(b))) {
    const p = path + name + '/', open = !!layout.open[`d:${r}/${p}`]
    out.push({key: p, name, depth, folder: true, open})
    if (open) walk(r, s, p, depth + 1, out)
  }
  for (const f of d.files) out.push({key: f, name: f.slice(path.length), depth, path: f})
  return out
}
const repos = computed(() => {
  const q = find.value.trim(), m = q && wordMatch(q, f => `${f.r}/${f.p}`)
  return repoKeys.value.map(r => {
    if (!q) return {r, rows: lists[r] && repoOpen(r) ? walk(r, trees.value[r]) : []}
    const hits = (lists[r]?.files || []).filter(p => m({r, p}))
    return {r, more: hits.length - MAX,
      rows: hits.slice(0, MAX).map(p => ({key: p, name: p.slice(p.lastIndexOf('/') + 1), dir: p.slice(0, p.lastIndexOf('/') + 1), path: p}))}
  }).filter(x => !q || x.rows.length)
})

function click(e, r, x) {
  if (x.folder) return toggle(`d:${r}/${x.key}`)
  const it = fileItem(r, x.path)
  e.ctrlKey || e.metaKey ? popOut(it) : openItem(it)
}
</script>

<template>
  <input v-model="find" class="find" placeholder="Filter by path" @keydown.esc="find = ''">
  <template v-for="x in repos" :key="x.r">
    <TreeHead :label="x.r" :open="repoOpen(x.r) || !!find.trim()" @toggle="layout.open['r:' + x.r] = !repoOpen(x.r)"
      @contextmenu.prevent="openMenu($event, repoItems(x.r))"/>
    <div v-for="f in x.rows" :key="f.key" class="file" :class="{sel: sansLines(sel) === fileItem(x.r, f.path)}"
        :style="{paddingLeft: 1.1 + (f.depth || 0) * .9 + 'rem'}" :title="f.path"
        @click="e => click(e, x.r, f)" @auxclick.middle="f.path && popOut(fileItem(x.r, f.path))"
        @contextmenu="e => f.folder && (e.preventDefault(), openMenu(e, dirItems(x.r, f)))">
      <Icon :n="f.folder ? f.open ? 'folderOpen' : 'folder' : viewerOf(f.name).icon"/><span>{{ f.name }}<i
        v-if="f.dir" class="ag-mut"> {{ f.dir }}</i></span></div>
    <p v-if="x.more > 0" class="ag-mut none">{{ x.more }} more; refine the filter.</p>
    <p v-if="lists[x.r]?.truncated && repoOpen(x.r)" class="ag-mut none">Only the first {{ lists[x.r].files.length }} files.</p>
  </template>
  <ContextMenu v-if="menu" :x="menu.x" :y="menu.y" :items="menu.items" @close="menu = null"/>
  <p v-if="!repos.length" class="ag-mut none">{{ find.trim() ? 'No match.' : 'No repos.' }}</p>
</template>

<style scoped>
.find { box-sizing: border-box; width: 100%; margin: 0 0 6px; padding: 3px 8px; border: 1px solid var(--w-rule);
  border-radius: 5px; background: none; color: inherit; font: inherit; font-size: .85rem; }
.find:focus { outline: 0; border-color: var(--w-saas); }
.none { margin: .25rem 1.4rem; }
.file { display: flex; gap: 6px; align-items: center; padding: 2px 6px; border-radius: 4px; cursor: pointer; }
.file .ic { color: var(--w-muted); flex: none; }
.file span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.file i { margin-left: 6px; font-style: normal; font-size: .8rem; }
.file:hover { background: color-mix(in srgb, currentColor 6%, transparent); }
.file.sel { background: color-mix(in srgb, var(--w-saas) 18%, transparent); }
</style>
