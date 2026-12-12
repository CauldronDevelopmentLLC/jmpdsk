<!-- The Terminals pane: the server's terminals, oldest first, then the tabs
     here whose terminal ended with the last server.  A click opens or
     focuses its tab; the pencil renames it, x closes it. -->
<script setup>
import {computed, ref} from 'vue'
import {openItem} from '../lib/layout.js'
import {now} from '../lib/store.js'
import {ago} from '../lib/format.js'
import {closeTerm, listed, tabbed, termName} from '../lib/terminal.js'
import Icon from './Icon.vue'
import TermName from './TermName.vue'

defineProps({sel: String})
const naming = ref(null)  // the terminal being renamed
const rows = computed(() => [...listed.value, ...tabbed().filter(id => !listed.value.some(l => l.id === id))
  .map(id => ({id, gone: true}))].map(t => ({...t,
  name: termName(t.id), st: t.gone ? 'ended' : t.exit != null ? `exit ${t.exit}` : 'running', age: (now.value, t.started && ago(t.started))})))
</script>

<template>
  <div v-for="t in rows" :key="t.id" class="row" :class="{sel: sel === 'term:' + t.id, dim: t.st !== 'running'}"
      :title="t.cwd" @click="openItem('term:' + t.id)">
    <span class="name" :class="{naming: naming === t.id}"><Icon n="terminal"/><TermName v-if="naming === t.id" :id="t.id" @done="naming = null"/>
      <span v-else class="txt">{{ t.name }}</span></span>
    <template v-if="naming !== t.id"><span class="pg-pill" :data-s="t.st">{{ t.st }}</span>
      <span class="age">{{ t.age }}</span></template>
    <button class="ag-icon act" title="Rename" @click.stop="naming = t.id"><Icon n="edit"/></button>
    <button class="ag-icon act" title="Close" @click.stop="closeTerm(t.id)"><Icon n="x"/></button>
    <span v-if="t.cwd" class="cwd ag-mut"><bdi>{{ t.cwd }}</bdi></span>
  </div>
  <p v-if="!rows.length" class="ag-mut none">No terminals.</p>
</template>

<style scoped>
.row { display: grid; grid-template-columns: 1fr auto 2.4rem 1.4rem 1.4rem; gap: 0 8px; align-items: center;
  padding: 3px 6px 3px .6rem; border-radius: 4px; cursor: pointer; }
.row:hover { background: color-mix(in srgb, currentColor 6%, transparent); }
.row.sel { background: color-mix(in srgb, var(--w-saas) 18%, transparent); }
.row.dim { opacity: .7; }
.name { display: flex; align-items: center; gap: 4px; min-width: 0; }
.name.naming { grid-column: span 3; }  /* over the state and age */
.txt, .cwd { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.cwd { grid-column: 1 / -1; padding-left: 20px; font-size: .78rem; direction: rtl; text-align: left; }  /* ellipsis first */
.age { text-align: right; color: var(--w-muted); font-size: .8rem; white-space: nowrap; }
.act { visibility: hidden; padding: 1px; }
.row:hover .act, .row.sel .act { visibility: visible; }
.none { margin: .25rem 1.4rem; }
</style>
