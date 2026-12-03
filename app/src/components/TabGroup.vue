<!-- A tab group: its tab strip and the tabs' views.  Every view stays mounted
     so docs and transcripts keep their state and scroll position. -->
<script setup>
import {computed} from 'vue'
import {layout, addTab, closeTab, select} from '../lib/layout.js'
import {itemInfo} from '../lib/store.js'
import Icon from './Icon.vue'
import TabView from './TabView.vue'

const props = defineProps({gi: Number})
const g = computed(() => layout.groups[props.gi])
const info = t => t.item ? itemInfo(t.item) : {icon: 'add', title: 'New tab'}
</script>

<template>
  <section class="group" :class="{active: layout.active === gi}" @pointerdown="layout.active = gi">
    <div class="strip">
      <div v-for="t in g.tabs" :key="t.id" class="tab" :class="{sel: t.id === g.sel}"
          :title="info(t).title" @click="select(gi, t)" @auxclick.middle="closeTab(gi, t)">
        <Icon :n="info(t).icon"/><span class="t">{{ info(t).title }}</span>
        <button class="ag-icon lock" :class="{on: t.locked}" :title="t.locked ? 'Unlock' : 'Lock'"
          @click.stop="t.locked = !t.locked"><Icon :n="t.locked ? 'lock' : 'unlock'"/></button>
        <button class="ag-icon" title="Close" @click.stop="closeTab(gi, t)"><Icon n="x"/></button>
      </div>
      <button class="ag-icon add" title="New tab" @click="addTab(gi)"><Icon n="add"/></button>
    </div>
    <div class="views">
      <TabView v-for="t in g.tabs" :key="t.id + ':' + t.item" :item="t.item" :class="{off: t.id !== g.sel}"/>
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
.tab .lock:not(.on) { visibility: hidden; }
.tab:hover .lock, .tab.sel .lock { visibility: visible; }
.lock.on { color: var(--w-saas); }
.add { align-self: center; margin: 0 4px; }
.views { position: relative; flex: 1; min-height: 0; }
.views > .off { visibility: hidden; }
.empty { margin: 1rem 1.25rem; }
</style>
