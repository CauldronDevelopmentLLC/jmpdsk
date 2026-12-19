<!-- The header across the top; the tree on the left; 1 to 3 tab groups -->
<script setup>
import {ref, watchEffect} from 'vue'
import {connect, workspace, pageTitle, notifyWaiting, openAsk, iconDot} from './lib/store.js'
import {layout, openItem, selTab} from './lib/layout.js'
import {zoomKeys} from './lib/zoom.js'
import {openDialog} from './lib/dialog.js'
import {copyText} from './lib/clipboard.js'
import I from './lib/icons.js'
import {watchClosed} from './lib/terminal.js'
import UsageHeader from './components/UsageHeader.vue'
import CertBanner from './components/CertBanner.vue'
import SidePanel from './components/SidePanel.vue'
import TabGroup from './components/TabGroup.vue'
import Grip from './components/Grip.vue'
import AppDialog from './components/AppDialog.vue'
import ImageDialog from './components/ImageDialog.vue'

connect(true)
notifyWaiting(openAsk)
watchClosed()
iconDot()
zoomKeys(el => {  // el's tab, else the active one
  if (!el) return selTab(layout.groups[layout.active])
  const id = +el.closest('[data-tab]')?.dataset.tab
  return layout.groups.flatMap(g => g.tabs).find(t => t.id === id)
})
watchEffect(() => document.title = pageTitle(workspace.value.title || 'jmpdsk'))
const groups = ref()

const resizeLeft = dx => layout.left = Math.min(Math.max(layout.left + dx, 180), innerWidth / 2)

// Groups size by flex-grow; a divider moves size between its neighbors
function resizeGroup(i, dx) {
  const gs = layout.groups, total = gs.reduce((s, g) => s + g.size, 0)
  const d = dx * total / groups.value.clientWidth, a = gs[i], b = gs[i + 1], min = .15 * total
  if (a.size + d < min || b.size - d < min) return
  a.size += d
  b.size -= d
}

// A code block's copy button: its code, a check for a moment after each copy
const copyCode = c => copyText(c.nextElementSibling.textContent).then(() => {
  c.innerHTML = I.check
  clearTimeout(c.timer)
  c.timer = setTimeout(() => c.innerHTML = I.copy, 1500)
}, () => {})

// Image links in transcripts open in a dialog; this also keeps a summary from toggling.
// Issue and doc references open their tab; with Ctrl, alone in a browser tab.
function click(e) {
  const c = e.target.closest('button.code-copy')
  if (c) return copyCode(c)
  const r = e.target.closest('a.ag-ref')
  if (r && !e.ctrlKey && !e.metaKey) {
    e.preventDefault()
    return openItem(decodeURIComponent(r.hash.slice(6)))
  }
  const a = e.target.closest('a.ag-img')
  if (!a) return
  e.preventDefault()
  openDialog(ImageDialog, {src: a.href})
}
</script>

<template>
  <div class="app" @click="click">
    <UsageHeader/>
    <CertBanner/>
    <div class="body">
      <SidePanel :style="{width: layout.left + 'px'}"/>
      <Grip @move="resizeLeft"/>
      <main ref="groups" class="groups">
        <template v-for="(g, i) in layout.groups" :key="i">
          <Grip v-if="i" @move="dx => resizeGroup(i - 1, dx)"/>
          <TabGroup :gi="i" :style="{flex: g.size + ' 1 0'}"/>
        </template>
      </main>
    </div>
    <AppDialog/>
  </div>
</template>

<style scoped>
.app { height: 100%; display: flex; flex-direction: column; }
.body { flex: 1; display: flex; min-height: 0; }
.body > nav { flex: none; }
.groups { flex: 1; display: flex; min-width: 0; }
</style>
