<!-- A tab group: its tab strip and the tabs' views.  Every view stays mounted
     so docs and transcripts keep their state and scroll position. -->
<script setup>
import {computed, ref} from 'vue'
import {layout, closeTab, moveTab, popOut, sansLines, select} from '../lib/layout.js'
import {agents, ctxPct, itemInfo, newSession, nodes, waitsOf} from '../lib/store.js'
import {leave, openFile, parseItem, unsaved} from '../lib/files.js'
import {heat} from '../lib/format.js'
import Icon from './Icon.vue'
import TermName from './TermName.vue'
import TabView from './TabView.vue'
import ContextMenu from './ContextMenu.vue'
import {pct, zoomTab} from '../lib/zoom.js'
import {closeTerm, configure, newTerminal} from '../lib/terminal.js'

const props = defineProps({gi: Number})
const g = computed(() => layout.groups[props.gi])
const info = t => t.item ? itemInfo(t.item) : {icon: 'add', title: 'New tab'}
// A terminal's tab asks first while its shell runs
const term = t => t.item?.startsWith('term:') && t.item.slice(5)
// A file's tab with unsaved edits: marked; closing, reloading or popping it out asks first
const dirty = t => t.item?.startsWith('file:') && unsaved.has(parseItem(t.item).url)
const sure = t => !dirty(t) || leave(parseItem(t.item).url)
const close = async t => term(t) ? closeTerm(term(t)) : await sure(t) && closeTab(props.gi, t)
// An agent's or session's tab: waiting on the owner, or working
const status = t => {
  const x = nodes.value.get(t.item)
  return x && (waitsOf(x).length ? 'wait' : ['working', 'running'].includes(x.st) && 'run')
}
// An agent's or session's tab: its context use, as a bar along its bottom
const ctx = t => ctxPct(nodes.value.get(t.item) || {})
const naming = ref(null)  // the tab whose terminal is being renamed

// Drag tabs within and between groups.  While dragging, docs' iframes ignore
// the pointer so they don't swallow the drop.
// Right-click menu: the tab's other actions; on the strip beside the tabs, what to open
const menu = ref(null)  // {x, y, t}
const openMenu = (e, t) => menu.value = {x: e.clientX, y: e.clientY, t}
const open = ['file', 'Open file…', openFile]
const items = t => !t ? [open, ['terminal', 'New terminal', newTerminal],
  ...agents.value.some(m => m.actions.includes('new')) ? [['agent', 'New session…', () => newSession()]] : []] : [
  ...t.item ? [['reload', 'Reload', async () => await sure(t) && (t.n = (t.n || 0) + 1)],
    ['popout', 'Open in its own browser tab', async () => await sure(t) && popOut(t.item)]] : [],
  ...term(t) ? [['edit', 'Rename…', () => naming.value = t.id],
    ['settings', 'Configure…', () => configure(term(t))]] : [],
  ['zoomIn', 'Zoom in', () => zoomTab(t, 1), true], ['zoomOut', 'Zoom out', () => zoomTab(t, -1), true],
  ['search', `Reset zoom (${pct(t.zoom)})`, () => zoomTab(t, 0)],
  [t.locked ? 'unlock' : 'lock', t.locked ? 'Unlock' : 'Lock', () => t.locked = !t.locked], open, ['x', 'Close', () => close(t)]]

const DND = 'application/x-jmpdsk-tab'
const over = ref(null)  // tab id, or 'end', under the pointer
function dragStart(e, t) {
  e.dataTransfer.setData(DND, JSON.stringify({gi: props.gi, id: t.id}))
  e.dataTransfer.effectAllowed = 'move'
  document.body.classList.add('dragging-tab')
}
const dragEnd = () => {document.body.classList.remove('dragging-tab'); over.value = null}
function dragOver(e, target) {
  if (!e.dataTransfer.types.includes(DND)) return
  e.preventDefault()
  over.value = target
}
function drop(e, beforeId = null) {
  const d = e.dataTransfer.getData(DND)
  over.value = null
  if (!d) return
  e.preventDefault()
  const {gi, id} = JSON.parse(d)
  moveTab(gi, id, props.gi, beforeId)
  dragEnd()
}
</script>

<template>
  <section class="group" :class="{active: layout.active === gi}" @pointerdown="layout.active = gi">
    <div class="strip" :class="{over: over === 'end'}" @dragover="dragOver($event, 'end')"
        @dragleave.self="over = null" @drop="drop($event)" @contextmenu.self.prevent="openMenu($event)">
      <div v-for="t in g.tabs" :key="t.id" class="tab"
          :class="[status(t), {sel: t.id === g.sel, over: over === t.id, locked: t.locked}]"
          :title="info(t).title + (t.zoom ? ' · ' + pct(t.zoom) : '')" :data-tab="t.id" :draggable="naming !== t.id" @dragstart="dragStart($event, t)" @dragend="dragEnd"
          @dragover.stop="dragOver($event, t.id)" @drop.stop="drop($event, t.id)"
          @click="select(gi, t)" @auxclick.middle="t.locked || close(t)" @contextmenu.prevent="openMenu($event, t)">
        <Icon :n="info(t).icon"/><TermName v-if="naming === t.id" :id="term(t)" @done="naming = null"/>
        <span v-else class="t" @dblclick="term(t) && (naming = t.id)">{{ info(t).title }}</span>
        <span v-if="dirty(t)" class="dirty" title="Unsaved changes"></span>
        <span v-if="t.zoom" class="zoom">{{ pct(t.zoom) }}</span>
        <span v-if="t.locked" class="x" title="Locked: close it from its menu"><Icon n="lock"/></span>
        <button v-else class="ag-icon x" title="Close" @click.stop="close(t)"><Icon n="x"/></button>
        <span v-if="ctx(t)" class="ag-ctx ctx" :title="`Context ${ctx(t).toFixed(0)}%`"><i
          :style="{width: ctx(t) + '%', background: heat(ctx(t))}"></i></span>
      </div>
    </div>
    <ContextMenu v-if="menu" :x="menu.x" :y="menu.y" :items="items(menu.t)" @close="menu = null"/>
    <div class="views" :class="{over: over === 'view'}" @dragover="dragOver($event, 'view')"
        @dragleave.self="over = null" @drop="drop($event)">
      <!-- t.n counts reloads: a new key remounts the view -->
      <TabView v-for="t in g.tabs" :key="`${t.id}:${sansLines(t.item)}:${t.n || 0}`" :item="t.item" :zoom="t.zoom"
        :data-tab="t.id" :class="{off: t.id !== g.sel}"/>
      <p v-if="!g.tabs.length" class="ag-mut empty">Pick an agent or a doc on the left.</p>
    </div>
  </section>
</template>

<style scoped>
.group { display: flex; flex-direction: column; min-width: 0; min-height: 0; }
.strip { display: flex; align-items: stretch; overflow-x: auto; scrollbar-width: none; flex: none; height: 32px;
  border-bottom: 1px solid var(--w-rule); background: var(--w-sunk); font-size: .82rem; }
.tab { position: relative; display: flex; gap: 4px; align-items: center; flex: 0 1 auto; min-width: 6rem;
  max-width: 16rem; padding: 0 8px;
  border-right: 1px solid var(--w-rule); cursor: pointer; color: var(--w-muted); }
.tab .ic { flex: none; }
.tab .t { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.tab .dirty { flex: none; width: 7px; height: 7px; border-radius: 50%; background: currentColor; }
.tab .zoom { flex: none; font-size: .7rem; opacity: .75; }
.tab.sel { background: var(--w-surface); color: var(--w-ink); margin-bottom: -1px; }
/* Agent status: working green, waiting on you amber */
.tab.run { --st: var(--w-ok); }
.tab.wait { --st: var(--w-warn); }
.tab:is(.run, .wait) { background: var(--st); color: var(--w-surface); }  /* as the board's boxes */
.group.active .tab.sel { box-shadow: inset 0 2px 0 var(--w-saas); }
/* Locked: closed only from its menu; its icon is colored */
.tab.locked > .ic { color: var(--w-saas); }
/* Close, or a locked tab's lock: on hover only, over the title's end */
.tab .x { position: absolute; right: 4px; padding: 2px; display: none; background: inherit; }
.tab:hover .x { display: grid; }
.views { position: relative; flex: 1; min-height: 0; }
.views > .off { visibility: hidden; }
.empty { margin: 1rem 1.25rem; }
.tab.over { box-shadow: inset 2px 0 0 var(--w-saas); }
.tab .ctx { position: absolute; left: 0; right: 0; bottom: 0; border-radius: 0; }
.strip.over { box-shadow: inset -2px 0 0 var(--w-saas); }
.views.over::after { content: ""; position: absolute; inset: 0; pointer-events: none;
  background: color-mix(in srgb, var(--w-saas) 10%, transparent); outline: 2px dashed var(--w-saas);
  outline-offset: -4px; }
:global(body.dragging-tab iframe) { pointer-events: none; }
</style>
