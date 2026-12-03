<!-- Per agent module: its login with Log in / Log out, plan limits (as the Claude
     Code extension shows them) with token totals in tooltips, and the token
     totals when sessions can be billed per token (a key); what waits on you,
     the notifications switch, the timers count and the tab group layout control -->
<script setup>
import {computed} from 'vue'
import {modules, now, timers, can, post, waiting, notifyState, enableNotify} from '../lib/store.js'
import {ago, kTok, cronText, until, heat} from '../lib/format.js'
import {layout, setGroups} from '../lib/layout.js'
import {openDialog, confirm, fail} from '../lib/dialog.js'
import Icon from './Icon.vue'
import LoginDialog from './LoginDialog.vue'
import WaitingDialog from './WaitingDialog.vue'

const resets = at => {
  const s = (new Date(at) - now.value * 1000) / 1000
  return s <= 0 ? 'resetting' : s < 86400 ? `resets in ${s / 3600 | 0}h ${(s % 3600) / 60 | 0}m` :
    'resets ' + new Date(at).toLocaleString([], {weekday: 'short', hour: '2-digit', minute: '2-digit'})
}

const SPANS = {five_hour: 'Last 5 h', seven_day: 'Last 7 days'}
const toks = t => `${kTok(t.output)} out, ${kTok(t.input)} in, ${kTok(t.cached)} cached, ${t.calls} calls`

const mods = computed(() => modules.value.map(m => {
  const t = m.tokens || {}
  const tip = k => t[k] ? `\n${SPANS[k]}: ${toks(t[k])}` : ''
  const bars = !m.plan ? [] : (m.usage?.limits || []).map(l => {
    const name = l.kind === 'session' ? 'Session' : l.model ? `Weekly · ${l.model}` : 'Weekly'
    const p = Math.round(l.percent ?? 0)
    return {name, p, resets: resets(l.resets_at),
      tip: `${name}: ${l.percent ?? 0}% used, ${resets(l.resets_at)}` +
        tip(l.kind === 'session' ? 'five_hour' : l.model ? '' : 'seven_day')}
  })
  const perToken = !m.plan || m.accounts?.some(a => a !== 'subscription')
  const totals = !perToken ? [] : Object.keys(SPANS).filter(k => t[k]).map(k => ({name: SPANS[k], text: toks(t[k])}))
  const l = m.login || {}
  const login = l.loggedIn == null ? null : !l.loggedIn ? 'Not logged in' :
    `${m.name}: ${l.email || 'logged in'} · ${l.authMethod === 'claude.ai' ? 'subscription' : l.authMethod}`
  return {m, bars, totals, login}
}))
const multi = computed(() => modules.value.length > 1)

async function logout(m) {
  if (!await confirm(`Log out of ${m.name} on this server? Sessions on the subscription stop ` +
    'working until you log in again.', 'Log out')) return
  const res = await post('logout', {module: m.id})
  if (res.error) fail(res.error)
}

const timersTip = computed(() => timers.value.map(t => `${t.session}: ${cronText(t.cron)}` +
  (t.next ? `, next in ${until(t.next)}` : '') + `\n  ${t.prompt.split('\n')[0].slice(0, 80)}`).join('\n'))
</script>

<template>
  <header class="usage">
    <template v-for="g in mods" :key="g.m.id">
      <b v-if="multi">{{ g.m.name }}</b>
      <span v-if="g.login" class="login">{{ g.login }}
        <template v-if="can(g.m.id, 'login')">
          <button v-if="g.m.login.loggedIn" class="ag-btn" @click="logout(g.m)">Log out</button>
          <button v-else class="ag-btn" @click="openDialog(LoginDialog, {module: g.m.id})">Log in</button>
        </template></span>
      <span v-for="b in g.bars" :key="b.name" class="use" :title="b.tip">
        <b>{{ b.name }}</b><span class="pg-bar"><i :style="{width: b.p + '%', background: heat(b.p)}"></i></span>
        <span class="ag-mut">{{ b.resets }}</span>
      </span>
      <template v-if="g.m.plan">
        <span v-if="g.bars.length" class="ag-mut">updated {{ ago(g.m.usage.updated) }} ago</span>
        <span v-else class="ag-mut">Plan usage appears when the server has fetched it.</span>
      </template>
      <span v-for="t in g.totals" :key="t.name" class="use" title="Tokens of all sessions">
        <b>{{ t.name }}</b><span class="ag-mut">{{ t.text }}</span></span>
    </template>
    <span class="right">
      <button v-if="waiting.length" class="waiting" title="Approvals and questions"
        @click="openDialog(WaitingDialog)"><Icon n="alert"/>Waiting on you ({{ waiting.length }})</button>
      <button v-if="notifyState === 'default'" class="ag-icon" @click="enableNotify"
        title="Enable notifications: when an agent waits on you and this page is hidden"><Icon n="bell"/></button>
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
.use, .login { display: flex; gap: 8px; align-items: center; }
.login .ag-btn { padding: 0 8px; font-size: .8rem; }
.use .pg-bar { width: 10rem; flex: none; }
.right { margin-left: auto; display: flex; gap: 16px; align-items: center; }
.waiting { display: flex; gap: 5px; align-items: center; padding: 1px 10px; border: 0; border-radius: 10px;
  background: var(--w-warn); color: var(--w-surface); font: 600 .82rem system-ui, sans-serif; cursor: pointer; }
.timers { display: flex; gap: 4px; align-items: center; color: var(--w-muted); cursor: default; }
.groups { display: flex; gap: 2px; }
.groups button { display: flex; gap: 2px; width: 26px; height: 20px; padding: 3px; cursor: pointer;
  border: 1px solid var(--w-rule); border-radius: 4px; background: none; }
.groups button.on { border-color: var(--w-saas); }
.groups i { flex: 1; border-radius: 1px; background: var(--w-muted); }
.groups .on i { background: var(--w-saas); }
</style>
