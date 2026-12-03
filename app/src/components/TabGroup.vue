<!-- A tab group: its tab strip and the tabs' views.  Every view stays mounted
     so docs and transcripts keep their state and scroll position. -->
<script setup>
import {computed, ref} from 'vue'
import {layout, addTab, closeTab, moveTab, popOut, select} from '../lib/layout.js'
import {itemInfo} from '../lib/store.js'
import Icon from './Icon.vue'
import TabView from './TabView.vue'

const props = defineProps({gi: Number})
const g = computed(() => layout.groups[props.gi])
const info = t => t.item ? itemInfo(t.item) : {icon: 'add', title: 'New tab'}

// Drag tabs within and between groups.  While dragging, docs' iframes ignore
// the pointer so they don't swallow the drop.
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
      <div v-for="t in g.tabs" :key="t.id" class="tab" :class="{sel: t.id === g.sel, over: over === t.id}"
          :title="info(t).title" draggable="true" @dragstart="dragStart($event, t)" @dragend="dragEnd"
          @dragover.stop="dragOver($event, t.id)" @drop.stop="drop($event, t.id)"
          @click="select(gi, t)" @auxclick.middle="closeTab(gi, t)">
        <Icon :n="info(t).icon"/><span class="t">{{ info(t).title }}</span>
        <button v-if="t.item" class="ag-icon reload" title="Reload" @click.stop="t.n = (t.n || 0) + 1"><Icon n="reload"/></button>
        <button v-if="t.item" class="ag-icon pop" title="Open in its own browser tab"
          @click.stop="popOut(t.item)"><Icon n="popout"/></button>
        <button class="ag-icon lock" :class="{on: t.locked}" :title="t.locked ? 'Unlock' : 'Lock'"
          @click.stop="t.locked = !t.locked"><Icon :n="t.locked ? 'lock' : 'unlock'"/></button>
        <button class="ag-icon" title="Close" @click.stop="closeTab(gi, t)"><Icon n="x"/></button>
      </div>
      <button class="ag-icon add" title="New tab" @click="addTab(gi)"><Icon n="add"/></button>
    </div>
    <div class="views" :class="{over: over === 'view'}" @dragover="dragOver($event, 'view')"
        @dragleave.self="over = null" @drop="drop($event)">
      <!-- t.n counts reloads: a new key remounts the view -->
      <TabView v-for="t in g.tabs" :key="`${t.id}:${t.item}:${t.n || 0}`" :item="t.item" :class="{off: t.id !== g.sel}"/>
      <p v-if="!g.tabs.length" class="ag-mut empty">Pick an agent or a doc on the left.</p>
    </div>
  </section>
</template>

<style scoped>
.group { display: flex; flex-direction: column; min-width: 0; min-height: 0; }
.strip { display: flex; align-items: stretch; overflow-x: auto; scrollbar-width: none; flex: none; height: 32px;
  border-bottom: 1px solid var(--w-rule); background: var(--w-sunk); font-size: .82rem; }
.tab { display: flex; gap: 4px; align-items: center; flex: 0 1 auto; min-width: 6rem; max-width: 16rem;
  padding: 0 4px 0 8px;
  border-right: 1px solid var(--w-rule); cursor: pointer; color: var(--w-muted); }
.tab .ic { flex: none; }
.tab .t { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.tab.sel { background: var(--w-surface); color: var(--w-ink); margin-bottom: -1px; }
.group.active .tab.sel { box-shadow: inset 0 2px 0 var(--w-saas); }
.tab .ag-icon { padding: 2px; }
.tab .lock:not(.on), .tab .pop { visibility: hidden; }
.tab .reload { visibility: hidden; }
.tab:hover .lock, .tab.sel .lock, .tab:hover .pop, .tab:hover .reload, .tab.sel .reload { visibility: visible; }
.lock.on { color: var(--w-saas); }
.add { align-self: center; margin: 0 4px; }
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
