<!-- A folder (item "dir:...", lib/files.js): its path, each part a link; its
     folders, then its files with lines and last change (/_files?dir=), each a
     link to its tab; then its README.md.  Names come from the repo's list. -->
<script setup>
import {computed, ref, watch} from 'vue'
import {changed} from '../lib/store.js'
import {dirItem, fileItem, lists, loadAll, parseDir, parseItem} from '../lib/files.js'
import {viewerOf} from '../lib/viewers.js'
import {ago} from '../lib/format.js'
import DocView from './DocView.vue'
import Icon from './Icon.vue'

const props = defineProps({item: String})  // fixed: TabView keys this by item
const {repo, path} = parseDir(props.item), pre = path ? path + '/' : ''
loadAll()

const parts = path ? path.split('/') : []
const crumbs = [[repo, dirItem(repo)], ...parts.map((p, i) => [p, dirItem(repo, parts.slice(0, i + 1).join('/'))])]
const href = it => '/#view=' + encodeURIComponent(it)

// Its folders and files, from the repo's list
const ls = computed(() => {
  const dirs = new Set(), files = []
  for (const f of lists[repo]?.files || []) if (f.startsWith(pre)) {
    const r = f.slice(pre.length), i = r.indexOf('/')
    i < 0 ? files.push(r) : dirs.add(r.slice(0, i))
  }
  return {dirs: [...dirs].sort((a, b) => a.localeCompare(b)), files}
})
const readme = computed(() => ls.value.files.find(f => /^readme\.md$/i.test(f)))

// Files' {name: [lines, mtime]}: again when the list or a file here changes
const stats = ref({})
const loadStats = () => fetch('/_files?' + new URLSearchParams({repo, dir: path || '.'}))
  .then(r => r.ok && r.json()).then(r => stats.value = r?.stats || {}).catch(() => {})
watch(() => lists[repo], loadStats, {immediate: true})
watch(changed, ps => ps.some(p => p.startsWith(`/${repo}/${pre}`)) && loadStats())
const files = computed(() => ls.value.files.map(n => {
  const [lines, t] = stats.value[n] || []
  return {n, lines: lines == null ? '' : lines + ' lines', age: t ? ago(t) + ' ago' : '',
    when: t && new Date(t * 1e3).toLocaleString()}
}))
</script>

<template>
  <div class="bar ag-mono">
    <template v-for="([name, it], i) in crumbs" :key="it"><span v-if="i">/</span><a class="ag-ref"
      :href="href(it)" target="_blank">{{ name }}</a></template>
  </div>
  <div class="dir">
    <div class="ls">
      <a v-for="n in ls.dirs" :key="n" class="ag-ref row" :href="href(dirItem(repo, pre + n))" target="_blank">
        <Icon n="folder"/><span class="name">{{ n }}</span></a>
      <a v-for="f in files" :key="f.n" class="ag-ref row" :href="href(fileItem(repo, pre + f.n))" target="_blank">
        <Icon :n="viewerOf(f.n).icon"/><span class="name">{{ f.n }}</span>
        <span class="ag-mut num">{{ f.lines }}</span><span class="ag-mut num" :title="f.when">{{ f.age }}</span></a>
      <p v-if="lists[repo] && !ls.dirs.length && !ls.files.length" class="ag-mut">No files.</p>
    </div>
    <DocView v-if="readme" :key="readme" :url="parseItem(fileItem(repo, pre + readme)).url"/>
  </div>
</template>

<style scoped>
.bar { display: flex; gap: 4px; align-items: center; padding: 3px 8px; border-bottom: 1px solid var(--w-rule);
  background: var(--w-surface); overflow: hidden; white-space: nowrap; color: var(--w-muted); }
.bar a:last-child { color: var(--w-ink); font-weight: 600; }
.dir { flex: 1; overflow: auto; background: var(--w-surface); }
.ls { max-width: 52rem; padding: 1rem 2rem 0; }
.row { display: flex; gap: 8px; align-items: center; padding: 2px 6px; border-radius: 4px; color: inherit;
  text-decoration: none; }
.row:hover { background: color-mix(in srgb, currentColor 6%, transparent); }
.row .ic { color: var(--w-muted); flex: none; }
.name { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.num { width: 6rem; text-align: right; font-size: .82rem; }
.dir > :deep(.md) { overflow: visible; margin-top: 1rem; border-top: 1px solid var(--w-rule); }
</style>
