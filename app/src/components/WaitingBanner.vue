<!-- A bar across the top while anything waits on the owner: the oldest ask,
     an Answer button that opens its tab and the rest in WaitingDialog -->
<script setup>
import {computed} from 'vue'
import {waiting, openAsk} from '../lib/store.js'
import {openDialog} from '../lib/dialog.js'
import Icon from './Icon.vue'
import WaitingDialog from './WaitingDialog.vue'

const w = computed(() => waiting.value[0])
</script>

<template>
  <div v-if="w" class="ag-banner" role="alert">
    <Icon n="alert"/><b>{{ w.who }}</b> waits on you:
    <span class="ag-mono what" :title="w.text">{{ w.tool ? w.text : 'In its terminal: ' + w.text }}</span>
    <button class="ag-btn answer" @click="openAsk(w)"><Icon n="reply"/>Answer</button>
    <button v-if="waiting.length > 1" class="more" title="Everything waiting on you"
      @click="openDialog(WaitingDialog)">+{{ waiting.length - 1 }} more</button>
  </div>
</template>

<style scoped>
.what { min-width: 0; overflow: hidden; text-overflow: ellipsis; }
button { flex: none; border: 0; cursor: pointer; font: 600 .82rem system-ui, sans-serif; }
.answer { margin-left: auto; padding: 2px 14px; border-radius: 5px; background: var(--w-surface); color: var(--w-warn); }
.more { padding: 0; background: none; color: inherit; text-decoration: underline; }
</style>
