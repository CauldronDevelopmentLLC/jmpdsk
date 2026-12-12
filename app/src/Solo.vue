<!-- One item alone in its browser tab (/#view=<item>): no tree, no tabs -->
<script setup>
import {reactive, watchEffect} from 'vue'
import {connect, itemInfo, pageTitle, iconDot} from './lib/store.js'
import {openDialog} from './lib/dialog.js'
import TabView from './components/TabView.vue'
import {zoomKeys} from './lib/zoom.js'
import AppDialog from './components/AppDialog.vue'
import ImageDialog from './components/ImageDialog.vue'

const props = defineProps({item: String})
connect()
iconDot()
const tab = reactive({})  // its zoom
zoomKeys(() => tab)
watchEffect(() => document.title = pageTitle(itemInfo(props.item).title + ' · jmpdsk'))

function click(e) {
  const a = e.target.closest('a.ag-img')
  if (!a) return
  e.preventDefault()
  openDialog(ImageDialog, {src: a.href})
}
</script>

<template>
  <div class="solo" @click="click"><TabView :item="item" :zoom="tab.zoom"/><AppDialog/></div>
</template>

<style scoped>
.solo { position: fixed; inset: 0; }
</style>
