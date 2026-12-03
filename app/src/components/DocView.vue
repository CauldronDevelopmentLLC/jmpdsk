<!-- A doc in an iframe.  Loaded without the live-reload script (one SSE
     connection per frame would exhaust the browser's per-host limit); the
     app reloads it instead, keeping its scroll position. -->
<script setup>
import {ref, watch} from 'vue'
import {changed} from '../lib/store.js'

const props = defineProps({url: String})
const frame = ref()
const src = props.url + (props.url.includes('?') ? '&' : '?') + 'noreload'
let y = 0

watch(changed, paths => {
  const w = frame.value?.contentWindow
  if (!w) return
  const used = new Set([w.location.pathname, ...w.performance.getEntriesByType('resource')
    .map(r => new URL(r.name).pathname)])
  if (!paths.some(p => used.has(p))) return
  y = w.scrollY
  w.location.reload()
})

const loaded = () => {
  if (y) frame.value.contentWindow.scrollTo(0, y)
  y = 0
}
</script>

<template><iframe ref="frame" :src="src" @load="loaded"></iframe></template>

<style scoped>
iframe { flex: 1; width: 100%; border: 0; background: var(--w-surface); color-scheme: auto; }
</style>
