<!-- A doc.  HTML loads in an iframe without the live-reload script (one SSE
     connection per frame would exhaust the browser's per-host limit); the
     app reloads it instead, keeping its scroll position.  Markdown renders
     here and is fetched again when its file changes. -->
<script setup>
import {ref, watch} from 'vue'
import {changed} from '../lib/store.js'
import {itemOfUrl} from '../lib/files.js'
import {openItem} from '../lib/layout.js'
import {markdown} from '../lib/format.js'
import {vCode} from '../lib/highlight.js'

const props = defineProps({url: String})
const [path, hash = ''] = props.url.split(/(?=#)/)  // an issue's ref may name a card
const md = path.endsWith('.md')
const frame = ref(), html = ref('')
const src = path + (path.includes('?') ? '&' : '?') + 'noreload' + hash
let y = 0

const fetchMd = () => fetch(props.url).then(r => r.ok ? r.text() : `# ${r.status} ${r.statusText}`)
  .then(t => html.value = markdown(t.replace(/^---\n[\s\S]*?\n---\n/, ''), true))  // no front matter
if (md) fetchMd()

watch(changed, paths => {
  if (md) return paths.includes(decodeURIComponent(path)) && fetchMd()
  const w = frame.value?.contentWindow
  if (!w) return
  const used = new Set([w.location.pathname, ...w.performance.getEntriesByType('resource')
    .map(r => new URL(r.name).pathname)])
  if (!paths.some(p => used.has(p))) return
  y = w.scrollY
  w.location.reload()
})

// Links in a markdown doc: a repo file opens in jmpdsk,
// #anchors scroll, anything else opens in a new browser tab
function click(e) {
  const a = e.target.closest('a[href]')
  if (!a) return
  e.preventDefault()
  const href = a.getAttribute('href'), u = new URL(href, location.origin + props.url)
  if (href.startsWith('#')) return e.currentTarget.querySelector(`[id="${CSS.escape(href.slice(1))}"]`)
    ?.scrollIntoView()
  const it = u.origin === location.origin && itemOfUrl(u.pathname + u.hash)
  if (it) {
    if (!location.hash.startsWith('#view=')) return openItem(it)
    location.hash = '#view=' + encodeURIComponent(it)  // a file alone: show it here
    return location.reload()
  }
  window.open(u.href, '_blank', 'noopener')
}

const loaded = () => {
  if (y) frame.value.contentWindow.scrollTo(0, y)
  y = 0
}
</script>

<template>
  <div v-if="md" v-code class="md" v-html="html" @click="click"></div>
  <iframe v-else ref="frame" :src="src" @load="loaded"></iframe>
</template>

<style scoped>
iframe { flex: 1; width: 100%; border: 0; background: var(--w-surface); color-scheme: auto; }
.md { flex: 1; overflow: auto; padding: 1.25rem 2rem 3rem; background: var(--w-surface);
  line-height: 1.55; }
.md > :deep(*) { max-width: 52rem; }
.md :deep(h1) { font-size: 1.6rem; margin: .2rem 0 .8rem; }
.md :deep(h2) { font-size: 1.25rem; margin: 1.4rem 0 .5rem; padding-bottom: .2rem;
  border-bottom: 1px solid var(--w-rule); }
.md :deep(h3) { font-size: 1.05rem; margin: 1.1rem 0 .4rem; }
.md :deep(p) { margin: 1rem 0; }
.md :deep(ul), .md :deep(ol) { margin: .4rem 0; padding-left: 1.5rem; }
.md :deep(code) { font-size: .88em; padding: 0 3px; border-radius: 3px; background: var(--w-sunk); }
.md :deep(pre) { padding: .6rem .8rem; border-radius: 4px; background: var(--w-sunk); overflow-x: auto;
  white-space: pre; font-size: .85rem; }
.md :deep(blockquote) { margin: .5rem 0; padding-left: .8rem; border-left: 3px solid var(--w-rule);
  color: var(--w-muted); }
.md :deep(table) { border-collapse: collapse; margin: .6rem 0; font-size: .9rem; }
.md :deep(th), .md :deep(td) { border: 1px solid var(--w-rule); padding: 3px 8px; text-align: left; }
</style>
