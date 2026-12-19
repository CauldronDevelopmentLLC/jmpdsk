<!-- A terminal tab (lib/terminal.js): its stored output, then the live stream
     from where that ends, or a new run's from its start.  zoom scales the font: CSS zoom breaks xterm's mouse math. -->
<script setup>
import {computed, onBeforeUnmount, onMounted, ref, watch} from 'vue'
import {Terminal} from '@xterm/xterm'
import {FitAddon} from '@xterm/addon-fit'
import {WebLinksAddon} from '@xterm/addon-web-links'
import '@xterm/xterm/css/xterm.css'
import {terms, history, input, resize, restart, subscribe, theme, unsubscribe} from '../lib/terminal.js'

const props = defineProps({id: String, zoom: {type: Number, default: 1}})
const FONT = 13
const el = ref(), info = computed(() => terms[props.id] || {})
const term = new Terminal({scrollback: 100000, fontSize: FONT * props.zoom, theme: theme(),
  fontFamily: 'ui-monospace, Menlo, Consolas, "DejaVu Sans Mono", monospace'})
const fit = new FitAddon(), dark = matchMedia('(prefers-color-scheme: dark)')
const retheme = () => term.options.theme = theme()
const ro = new ResizeObserver(() => fit.fit())
let live = true
// xterm parses each write whole: in slices it can yield to the page between
const write = b => {for (let i = 0; i < b.length; i += 32768) term.write(b.subarray(i, i + 32768))}

term.loadAddon(fit)
term.loadAddon(new WebLinksAddon())
// Only the window with the focus talks to the shell: each window showing it
// would answer its queries (cursor position, colors...), and vi takes the extra
// answers as keys.  Losing the focus is still told.
const mine = d => document.hasFocus() || d === '\x1b[O'
term.onData(d => mine(d) && input(props.id, d))
term.onBinary(d => mine(d) && input(props.id, d, true))
term.onResize(({cols, rows}) => resize(props.id, cols, rows))
term.onTitleChange(t => terms[props.id] && (terms[props.id].title = t))
watch(() => props.zoom, z => {term.options.fontSize = FONT * z; fit.fit()})

onMounted(async () => {
  term.open(el.value)
  fit.fit()
  ro.observe(el.value)
  dark.addEventListener('change', retheme)
  if (el.value.checkVisibility({visibilityProperty: true})) term.focus()
  const data = await history(props.id)
  if (!live) return
  write(data)
  subscribe(props.id, write, () => {term.reset(); resize(props.id, term.cols, term.rows)})
})
onBeforeUnmount(() => {
  live = false
  ro.disconnect()
  dark.removeEventListener('change', retheme)
  unsubscribe(props.id)
  term.dispose()
})
</script>

<template>
  <div class="tv">
    <div ref="el" class="xt"></div>
    <div v-if="info.gone || info.exit != null" class="ended">
      <span>{{ info.gone ? 'This terminal ended when jmpdsk restarted.' : `Exited with code ${info.exit}.` }}</span>
      <button class="ag-btn" @click="restart(id, term.cols, term.rows)">Restart</button>
    </div>
  </div>
</template>

<style scoped>
.tv { flex: 1; display: flex; flex-direction: column; min-height: 0; background: var(--w-surface); }
.xt { flex: 1; min-height: 0; padding: 4px 0 0 8px; }
.ended { display: flex; gap: 12px; align-items: center; padding: 6px 12px; font-size: .85rem;
  border-top: 1px solid var(--w-rule); background: var(--w-sunk); }
</style>
