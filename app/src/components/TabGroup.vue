<!-- A tab group: its tab strip and the tabs' views.  Every view stays mounted
     so docs and transcripts keep their state and scroll position. -->
<script setup>
import {computed, onBeforeUnmount, ref} from 'vue'
import {layout, closeTab, moveTab, popOut, sansLines, select} from '../lib/layout.js'
import {itemInfo} from '../lib/store.js'
import Icon from './Icon.vue'
import TermName from './TermName.vue'
import TabView from './TabView.vue'
import {pct, zoomTab} from '../lib/zoom.js'
import {closeTerm} from '../lib/terminal.js'

const props = defineProps({gi: Number})
const g = computed(() => layout.groups[props.gi])
const info = t => t.item ? itemInfo(t.item) : {icon: 'add', title: 'New tab'}
// A terminal's tab asks first while its shell runs
const term = t => t.item?.startsWith('term:') && t.item.slice(5)
const close = t => term(t) ? closeTerm(term(t)) : closeTab(props.gi, t)
const naming = ref(null)  // the tab whose terminal is being renamed

// Drag tabs within and between groups.  While dragging, docs' iframes ignore
// the pointer so they don't swallow the drop.
// Right-click menu: the tab's other actions
const menu = ref(null)  // {x, y, t}
const openMenu = (e, t) => menu.value = {x: e.clientX, y: e.clientY, t}
const closeMenu = () => menu.value = null
const act = f => {f(menu.value.t); closeMenu()}
const esc = e => e.key === 'Escape' && closeMenu()
addEventListener('pointerdown', closeMenu)
addEventListener('keydown', esc)
addEventListener('blur', closeMenu)
onBeforeUnmount(() => {removeEventListener('pointerdown', closeMenu); removeEventListener('keydown', esc)
  removeEventListener('blur', closeMenu)})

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
        @dragleave.self="over = null" @drop="drop($event)">
      <div v-for="t in g.tabs" :key="t.id" class="tab"
          :class="{sel: t.id === g.sel, over: over === t.id, locked: t.locked}"
          :title="info(t).title + (t.zoom ? ' · ' + pct(t.zoom) : '')" :data-tab="t.id" :draggable="naming !== t.id" @dragstart="dragStart($event, t)" @dragend="dragEnd"
          @dragover.stop="dragOver($event, t.id)" @drop.stop="drop($event, t.id)"
          @click="select(gi, t)" @auxclick.middle="t.locked || close(t)" @contextmenu.prevent="openMenu($event, t)">
        <Icon :n="info(t).icon"/><TermName v-if="naming === t.id" :id="term(t)" @done="naming = null"/>
        <span v-else class="t" @dblclick="term(t) && (naming = t.id)">{{ info(t).title }}</span>
        <span v-if="t.zoom" class="zoom">{{ pct(t.zoom) }}</span>
        <span v-if="t.locked" class="x" title="Locked: close it from its menu"><Icon n="lock"/></span>
        <button v-else class="ag-icon x" title="Close" @click.stop="close(t)"><Icon n="x"/></button>
      </div>
    </div>
    <div v-if="menu" class="menu" :style="{left: menu.x + 'px', top: menu.y + 'px'}" @pointerdown.stop>
      <button v-if="menu.t.item" @click="act(t => t.n = (t.n || 0) + 1)"><Icon n="reload"/>Reload</button>
      <button v-if="menu.t.item" @click="act(t => popOut(t.item))"><Icon n="popout"/>Open in its own browser tab</button>
      <button v-if="term(menu.t)" @click="act(t => naming = t.id)"><Icon n="edit"/>Rename…</button>
      <button @click="zoomTab(menu.t, 1)"><Icon n="zoomIn"/>Zoom in</button>
      <button @click="zoomTab(menu.t, -1)"><Icon n="zoomOut"/>Zoom out</button>
      <button @click="act(t => zoomTab(t, 0))"><Icon n="search"/>Reset zoom ({{ pct(menu.t.zoom) }})</button>
      <button @click="act(t => t.locked = !t.locked)"><Icon :n="menu.t.locked ? 'unlock' : 'lock'"/>{{
        menu.t.locked ? 'Unlock' : 'Lock' }}</button>
      <button @click="act(close)"><Icon n="x"/>Close</button>
    </div>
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
.tab .zoom { flex: none; font-size: .7rem; color: var(--w-muted); }
.tab.sel { background: var(--w-surface); color: var(--w-ink); margin-bottom: -1px; }
.group.active .tab.sel { box-shadow: inset 0 2px 0 var(--w-saas); }
/* Locked: closed only from its menu; its icon is colored */
.tab.locked > .ic { color: var(--w-saas); }
/* Close, or a locked tab's lock: on hover only, over the title's end */
.tab .x { position: absolute; right: 4px; padding: 2px; display: none; background: inherit; }
.tab:hover .x { display: grid; }
.tab:not(.sel) .x { background: var(--w-sunk); }
.tab.sel .x { background: var(--w-surface); }
.menu { position: fixed; z-index: 50; display: flex; flex-direction: column; padding: 4px 0; min-width: 12rem;
  background: var(--w-surface); border: 1px solid var(--w-rule); border-radius: 6px;
  box-shadow: 0 4px 16px rgb(0 0 0 / .18); font-size: .85rem; }
.menu button { display: flex; gap: 8px; align-items: center; padding: 4px 12px; border: 0; background: none;
  color: var(--w-ink); font: inherit; text-align: left; cursor: pointer; }
.menu button:hover { background: color-mix(in srgb, var(--w-saas) 14%, transparent); }
.views { position: relative; flex: 1; min-height: 0; }
.views > .off { visibility: hidden; }
.empty { margin: 1rem 1.25rem; }
.tab.over { box-shadow: inset 2px 0 0 var(--w-saas); }
.strip.over { box-shadow: inset -2px 0 0 var(--w-saas); }
.views.over::after { content: ""; position: absolute; inset: 0; pointer-events: none;
  background: color-mix(in srgb, var(--w-saas) 10%, transparent); outline: 2px dashed var(--w-saas);
  outline-offset: -4px; }
:global(body.dragging-tab iframe) { pointer-events: none; }
</style>
