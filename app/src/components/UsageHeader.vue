<!-- Plan limits (as the Claude Code extension shows them) with token totals in
     tooltips, the timers count and the tab group layout control -->
<script setup>
import {computed} from 'vue'
import {state, now, timers} from '../lib/store.js'
import {ago, kTok, cronText, until} from '../lib/format.js'
import {layout, setGroups} from '../lib/layout.js'
import Icon from './Icon.vue'

const resets = at => {
  const s = (new Date(at) - now.value * 1000) / 1000
  return s <= 0 ? 'resetting' : s < 86400 ? `resets in ${s / 3600 | 0}h ${(s % 3600) / 60 | 0}m` :
    'resets ' + new Date(at).toLocaleString([], {weekday: 'short', hour: '2-digit', minute: '2-digit'})
}

const bars = computed(() => {
  const t = state.value.tokens || {}
  const toks = k => t[k] ? `\n${k === 'five_hour' ? 'Last 5 h' : 'Last 7 days'}: ` +
    `${kTok(t[k].output)} out, ${kTok(t[k].input)} in, ${kTok(t[k].cached)} cached, ` +
    `${t[k].calls} calls` : ''
  return (state.value.usage?.limits || []).map(l => {
    const name = l.kind === 'session' ? 'Session' : l.model ? `Weekly · ${l.model}` : 'Weekly'
    const p = Math.round(l.percent ?? 0)
    return {name, p, hi: p > 80 || l.severity !== 'normal', resets: resets(l.resets_at),
      tip: `${name}: ${l.percent ?? 0}% used, ${resets(l.resets_at)}` +
        toks(l.kind === 'session' ? 'five_hour' : l.model ? '' : 'seven_day')}
  })
})

const timersTip = computed(() => timers.value.map(t => `${t.session}: ${cronText(t.cron)}` +
  (t.next ? `, next in ${until(t.next)}` : '') + `\n  ${t.prompt.split('\n')[0].slice(0, 80)}`).join('\n'))
</script>

<template>
  <header class="usage">
    <span v-for="b in bars" :key="b.name" class="use" :title="b.tip">
      <b>{{ b.name }}</b><span class="pg-bar"><i :style="{width: b.p + '%'}" :data-hi="b.hi"></i></span>
      <span class="ag-mut">{{ b.resets }}</span>
    </span>
    <span v-if="bars.length" class="ag-mut">updated {{ ago(state.usage.updated) }} ago</span>
    <span v-else class="ag-mut">Plan usage appears when the server has reached Anthropic.</span>
    <span class="right">
      <span v-if="timers.length" class="timers" :title="timersTip"><Icon n="timer"/>{{ timers.length }}</span>
      <span class="groups" title="Tab groups">
        <button v-for="n in 3" :key="n" :class="{on: layout.groups.length === n}" @click="setGroups(n)">
          <i v-for="k in n" :key="k"></i></button>
      </span>
    </span>
  </header>
</template>

<style scoped>
.usage { display: flex; flex-wrap: wrap; gap: 6px 24px; align-items: center; padding: .4rem 1rem;
  border-bottom: 1px solid var(--w-rule); font-size: .85rem; }
.use { display: flex; gap: 8px; align-items: center; }
.use .pg-bar { width: 10rem; flex: none; }
.right { margin-left: auto; display: flex; gap: 16px; align-items: center; }
.timers { display: flex; gap: 4px; align-items: center; color: var(--w-muted); cursor: default; }
.groups { display: flex; gap: 2px; }
.groups button { display: flex; gap: 2px; width: 26px; height: 20px; padding: 3px; cursor: pointer;
  border: 1px solid var(--w-rule); border-radius: 4px; background: none; }
.groups button.on { border-color: var(--w-saas); }
.groups i { flex: 1; border-radius: 1px; background: var(--w-muted); }
.groups .on i { background: var(--w-saas); }
</style>
