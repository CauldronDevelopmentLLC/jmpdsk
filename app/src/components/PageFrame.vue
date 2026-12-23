<!-- An HTML page of a repo, an artifact or elsewhere, sandboxed by the server
     (jmpdsk/pages.py); widgets/page.js in it tells what it needs.  The frame
     around it keeps it from moving to another site, which could carry data
     off.  A site it may not load from is asked about above it. -->
<script setup>
import {ref, watch, onMounted, onUnmounted} from 'vue'
import {changed, send, settings} from '../lib/store.js'
import {confirm, fail} from '../lib/dialog.js'
import {zoomFrame} from '../lib/zoom.js'
import Icon from './Icon.vue'

const props = defineProps({url: String})  // its path, with an #anchor
const emit = defineEmits(['link'])  // a link to follow, a URL of this server
const frame = ref(), asks = ref([])  // the sites blocked, to allow
const attr = s => s.replace(/&/g, '&amp;').replace(/"/g, '&quot;')
const [path, hash = ''] = props.url.split(/(?=#)/), page = decodeURIComponent(path)
const doc = `<!doctype html><meta http-equiv="Content-Security-Policy" content="frame-src ${location.origin}">
<style>html, body, iframe { margin: 0; border: 0; width: 100%; height: 100%; display: block; }</style>
<iframe src="${attr(location.origin + path + '?page' + hash)}"></iframe>`

const inner = () => frame.value?.contentWindow?.frames[0]
const tell = (jmpdsk, d) => inner()?.postMessage({jmpdsk, ...d}, '*')
watch(changed, paths => tell('changed', {paths: [...paths]}))
const allowed = () => settings.value.sites?.[page] || []

async function follow(url) {
  const u = new URL(url)
  if (u.origin === location.origin) {
    const own = page.match(/^\/_a\/[^/]+\//)?.[0]  // an artifact's other files: not items of the app
    return own && u.pathname.startsWith(own) ? window.open(u.href, '_blank', 'noopener') : emit('link', u)
  }
  if (allowed().some(s => s === '*' || s === u.origin) || await confirm(`This page's link leaves jmpdsk. Open it?\n${u.href}`, 'Open'))
    window.open(u.href, '_blank', 'noopener')
}
const on = {
  link: d => follow(d.url),
  zoom: d => zoomFrame(frame.value, Math.sign(d.d)),
  blocked: ({site}) => /^https?:\/\/[a-z0-9.-]+(:\d+)?$/.test(site) && !asks.value.includes(site) && asks.value.push(site),
}
const hear = e => e.source === inner() && on[e.data?.jmpdsk]?.(e.data)
onMounted(() => addEventListener('message', hear))
onUnmounted(() => removeEventListener('message', hear))

const drop = s => asks.value = asks.value.filter(x => s !== '*' && x !== s)
async function allow(s) {  // *: any site
  const r = await send('/_settings', {sites: {...settings.value.sites, [page]: s === '*' ? [s] : [...new Set([...allowed(), s])]}})
  if (r.error) return fail(r.error)
  settings.value = r
  drop(s)
  tell('reload')
}
</script>

<template>
  <div class="page">
    <p v-for="s in asks" :key="s" class="ask">This page wants to load from <b>{{ s }}</b>
      <button class="ag-btn" @click="allow(s)"><Icon n="check"/>Allow</button>
      <button class="ag-btn" title="Let this page load from any site" @click="allow('*')">Allow All</button>
      <button class="ag-icon" title="Keep it blocked" @click="drop(s)"><Icon n="x"/></button></p>
    <iframe ref="frame" :srcdoc="doc"></iframe>
  </div>
</template>

<style scoped>
.page { flex: 1; display: flex; flex-direction: column; min-height: 0; }
iframe { flex: 1; width: 100%; border: 0; background: var(--w-surface); color-scheme: auto; }
.ask { display: flex; gap: 8px; align-items: center; margin: 0; padding: 4px 12px; font-size: .85rem;
  border-bottom: 1px solid var(--w-rule); background: color-mix(in srgb, var(--w-app) 12%, var(--w-surface)); }
.ask b { margin-right: auto; }
</style>
