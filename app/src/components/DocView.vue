<!-- A doc.  HTML is sandboxed in a frame (PageFrame.vue).  Markdown renders
     here and is fetched again when its file changes; its outline button lists
     the headings, as on GitHub. -->
<script setup>
import {computed, ref, watch} from 'vue'
import {changed} from '../lib/store.js'
import {itemOfUrl} from '../lib/files.js'
import {openItem} from '../lib/layout.js'
import {markdown} from '../lib/format.js'
import {vCode} from '../lib/highlight.js'
import Icon from './Icon.vue'
import PageFrame from './PageFrame.vue'

const props = defineProps({url: String})
const [path] = props.url.split('#')  // an issue's ref may name a card
const md = path.endsWith('.md')
const html = ref('')

const fetchMd = () => fetch(props.url).then(r => r.ok ? r.text() : `# ${r.status} ${r.statusText}`)
  .then(t => html.value = markdown(t.replace(/^---\n[\s\S]*?\n---\n/, ''), true,  // no front matter
    u => new URL(u, location.origin + path).pathname))  // images relative to the doc
if (md) fetchMd()

watch(changed, paths => md && paths.includes(decodeURIComponent(path)) && fetchMd())

// Links in a markdown doc: a repo file opens in jmpdsk,
// #anchors scroll, images are the app's (a popup), anything else opens in a
// new browser tab
function click(e) {
  const a = e.target.closest('a[href]')
  if (!a || a.matches('.ag-img')) return
  e.preventDefault()
  const href = a.getAttribute('href'), u = new URL(href, location.origin + props.url)
  if (href.startsWith('#')) return e.currentTarget.querySelector(`[id="${CSS.escape(href.slice(1))}"]`)
    ?.scrollIntoView()
  follow(u) || window.open(u.href, '_blank', 'noopener')
}
// Show the file at u, if it is one: true
function follow(u) {
  const it = u.origin === location.origin && itemOfUrl(u.pathname + u.hash)
  if (!it) return
  if (!location.hash.startsWith('#view=')) openItem(it)
  else {
    location.hash = '#view=' + encodeURIComponent(it)  // a file alone: show it here
    location.reload()
  }
  return true
}

// Outline: the headings, filtered; a pick scrolls to it
const box = ref(), toc = ref(null), filter = ref('')
function outline() {
  filter.value = ''
  toc.value = toc.value ? null : [...box.value.querySelectorAll('h1, h2, h3, h4, h5, h6')]
    .map(h => ({h, n: +h.tagName[1], t: h.textContent}))
}
const top = computed(() => Math.min(...toc.value.map(x => x.n)))
const shown = computed(() => toc.value.filter(x => x.t.toLowerCase().includes(filter.value.toLowerCase())))
const go = x => (x.h.scrollIntoView(), toc.value = null)
</script>

<template>
  <div v-if="md" class="wrap">
    <div ref="box" v-code class="md doc" v-html="html" @click="click"></div>
    <button class="ag-icon outline" title="Outline" @click="outline"><Icon n="outline"/></button>
    <template v-if="toc">
      <div class="shade" @click="toc = null"></div>
      <div class="ag-pop toc" @keydown.esc="toc = null">
        <input v-model="filter" placeholder="Filter headings" autofocus @keydown.enter="shown[0] && go(shown[0])">
        <div class="list">
          <button v-for="x in shown" :key="x.h.id + x.t" :style="{paddingLeft: 10 + 12 * (x.n - top) + 'px'}"
            @click="go(x)">{{ x.t }}</button>
        </div>
      </div>
    </template>
  </div>
  <PageFrame v-else :url="url" @link="follow"/>
</template>

<style scoped>
.wrap { flex: 1; display: flex; min-height: 0; position: relative; }
.md { flex: 1; overflow: auto; padding: 32px; }
.outline { position: absolute; top: 6px; right: 18px; background: var(--w-surface); }
.shade { position: absolute; inset: 0; }
.toc { top: 34px; bottom: auto; left: auto; right: 18px; width: 20rem; padding: 6px 0;
  display: flex; flex-direction: column; max-height: calc(100% - 50px); }
.toc input { margin: 0 8px 6px; }
.list { overflow: auto; }
.toc button { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; text-align: left; }
.md > :deep(*) { max-width: 980px; }
</style>
