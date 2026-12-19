<!-- The modal host: shows dialog.value, closes on Escape or a backdrop click -->
<script setup>
import {ref, watch, nextTick} from 'vue'
import {dialog, closeDialog} from '../lib/dialog.js'

const el = ref()
let down  // where the press began: a drag out of the dialog is no backdrop click
watch(dialog, async d => {
  await nextTick()
  if (d && !el.value.open) el.value.showModal()
  if (!d && el.value.open) el.value.close()
})
</script>

<template>
  <dialog ref="el" class="ag-dlg" @close="closeDialog()"
    @mousedown="down = $event.target" @click="$event.target === el && down === el && closeDialog()">
    <component v-if="dialog" :is="dialog.is" v-bind="dialog.props" @done="closeDialog"/>
  </dialog>
</template>
