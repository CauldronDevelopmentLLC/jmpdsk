<!-- In the header: the oldest ask waiting on the owner, an Answer button
     that opens its tab and the rest in WaitingDialog; else, blue, the
     sessions working, each a link to its tab.  While neither, it keeps its
     place and size, empty, so the header never moves. -->
<script setup>
import {computed} from 'vue'
import {waiting, openAsk, state, nodes} from '../lib/store.js'
import {openDialog} from '../lib/dialog.js'
import {openItem} from '../lib/layout.js'
import Icon from './Icon.vue'
import WaitingDialog from './WaitingDialog.vue'

const w = computed(() => waiting.value[0]), x = computed(() => w.value || {who: '', text: ''})
const working = computed(() => state.value.sessions.filter(s => s.state === 'working')
  .map(s => ({id: s.id, desc: nodes.value.get(s.id)?.desc || s.id.slice(0, 8)})))
</script>

<template>
  <div v-if="!w && working.length" class="ag-banner work">
    <Icon n="agent"/><b>{{ working.length }} working:</b>
    <span class="names"><a v-for="s in working" :key="s.id" href="" @click.prevent="openItem(s.id)">{{ s.desc }}</a></span>
  </div>
  <div v-else class="ag-banner" :class="{idle: !w}" :role="w && 'alert'" :aria-hidden="!w">
    <Icon n="alert"/><b>{{ x.who }}</b> waits on you:
    <span class="ag-mono what" :title="x.text">{{ x.tool ? x.text : 'In its terminal: ' + x.text }}</span>
    <button class="ag-btn answer" @click="openAsk(w)"><Icon n="reply"/>Answer</button>
    <button v-if="waiting.length > 1" class="more" title="Everything waiting on you"
      @click="openDialog(WaitingDialog)">+{{ waiting.length - 1 }} more</button>
  </div>
</template>

<style scoped>
b, .what, .names { min-width: 0; overflow: hidden; text-overflow: ellipsis; }
button { flex: none; border: 0; cursor: pointer; font: 600 .82rem system-ui, sans-serif; }
.answer { margin-left: auto; padding: 2px 14px; border-radius: 5px; background: var(--w-surface); color: var(--w-warn); }
.more { padding: 0; background: none; color: inherit; text-decoration: underline; }
.idle { visibility: hidden; }
.work { background: var(--w-saas); }
.names a { color: inherit; margin-right: 12px; }
</style>
