<!-- The Issues pane, an overview: the board; each repo with its active issues
     and what waits on the owner in it, opening the repo's list (right-click:
     export or import its issues); then "Waiting on me" -->
<script setup>
import {computed, ref} from 'vue'
import {layout, openItem, popOut} from '../lib/layout.js'
import {repos, active, waitingOn, waits, exportIssues, importIssues} from '../lib/issues.js'
import TreeHead from './TreeHead.vue'
import Icon from './Icon.vue'
import IssueRow from './IssueRow.vue'
import ContextMenu from './ContextMenu.vue'

defineProps({sel: String})
const rows = computed(() => repos.value.map(r => {
  const l = active.value.filter(i => i.repo === r.key)
  return {key: r.key, n: l.length, wait: waits(l)}
}))
const waitList = computed(() => [['Ready for review', waitingOn.value.review], ['Questions', waitingOn.value.questions],
  ['Decisions', waitingOn.value.decisions]].filter(w => w[1].length))
const meOpen = computed(() => layout.open.iw !== false)
const open = (e, item) => e.ctrlKey || e.metaKey ? popOut(item) : openItem(item)
const menu = ref(null)  // right-click on a repo: {x, y, r}
const items = r => [['download', 'Export issues…', () => exportIssues(r)], ['upload', 'Import issues…', () => importIssues(r)]]
</script>

<template>
  <div class="repo" :class="{sel: sel === 'board'}" title="Every repo's work by project"
      @click="open($event, 'board')" @auxclick.middle="popOut('board')"><Icon n="board"/><span class="name">Board</span></div>
  <div v-for="r in rows" :key="r.key" class="repo" :class="{sel: sel === 'issues:' + r.key}"
      :title="`${r.n} active issues`" @click="open($event, 'issues:' + r.key)" @auxclick.middle="popOut('issues:' + r.key)"
      @contextmenu.prevent="menu = {x: $event.clientX, y: $event.clientY, r: r.key}">
    <Icon n="issues"/><span class="name">{{ r.key }}</span><span class="ag-mut">{{ r.n }}</span>
    <b v-if="r.wait" class="badge" title="Done issues to confirm and open questions">{{ r.wait }}</b></div>

  <TreeHead top label="Waiting on me" :open="meOpen" @toggle="layout.open.iw = !meOpen"/>
  <template v-for="[name, l] in meOpen ? waitList : []" :key="name">
    <TreeHead :label="`${name} ${l.length}`" :open="layout.open['iw:' + name] !== false"
      @toggle="layout.open['iw:' + name] = layout.open['iw:' + name] === false"/>
    <template v-if="layout.open['iw:' + name] !== false">
      <IssueRow v-for="i in l" :key="i.ref" :i="i" :sel="sel === 'issue:' + i.ref" @click="open($event, 'issue:' + i.ref)"/>
    </template>
  </template>
  <p v-if="meOpen && !waitList.length" class="ag-mut none">Nothing waits on you.</p>
  <ContextMenu v-if="menu" :x="menu.x" :y="menu.y" :items="items(menu.r)" @close="menu = null"/>
</template>

<style scoped>
.repo { display: flex; gap: 6px; align-items: center; padding: 3px 6px; border-radius: 4px; cursor: pointer; }
.repo .ic { color: var(--w-muted); }
.name { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.repo .ag-mut { font-size: .8rem; }
.repo:hover { background: color-mix(in srgb, currentColor 6%, transparent); }
.repo.sel { background: color-mix(in srgb, var(--w-saas) 18%, transparent); }
.badge { padding: 0 6px; border-radius: 8px; font-size: .75rem; color: var(--w-surface); background: var(--w-warn); }
.none { margin: .25rem 1.4rem; }
</style>
