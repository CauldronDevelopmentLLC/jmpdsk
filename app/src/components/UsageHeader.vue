<!-- Per agent: its login with Log in / Log out, plan limits (as the Claude
     Code extension shows them) with token totals in tooltips, also on the
     login when sessions can be billed per token (a key); what waits on the
     owner; the notifications switch, the timers count, the tab group
     layout control, Restart server and the settings -->
<script setup>
import {computed} from 'vue'
import {agents, state, now, timers, can, post, send, notifyState, enableNotify} from '../lib/store.js'
import {ago, kTok, cronText, until, heat} from '../lib/format.js'
import {layout, setGroups} from '../lib/layout.js'
import {openDialog, confirm, fail} from '../lib/dialog.js'
import Icon from './Icon.vue'
import AppSettingsDialog from './AppSettingsDialog.vue'
import LoginDialog from './LoginDialog.vue'
import WaitingBanner from './WaitingBanner.vue'

const resets = at => {
  const s = (new Date(at) - now.value * 1000) / 1000
  return s <= 0 ? 'resetting' : s < 86400 ? `resets in ${s / 3600 | 0}h ${(s % 3600) / 60 | 0}m` :
    'resets ' + new Date(at).toLocaleString([], {weekday: 'short', hour: '2-digit', minute: '2-digit'})
}

const SPANS = {five_hour: 'Last 5 h', seven_day: 'Last 7 days'}
const toks = t => `${kTok(t.output)} out, ${kTok(t.input)} in, ${kTok(t.cached)} cached, ${t.calls} calls`

const mods = computed(() => agents.value.map(m => {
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
  const totals = !perToken ? '' : Object.keys(SPANS).filter(k => t[k]).map(k => `\n${SPANS[k]}: ${toks(t[k])}`).join('')
  const l = m.login || {}
  const login = l.loggedIn == null ? null : !l.loggedIn ? (l.expired ? 'Login expired' : 'Not logged in') :
    `${m.name}: ${l.email || 'logged in'} · ${l.authMethod === 'claude.ai' ? 'subscription' : l.authMethod}`
  return {m, bars, login, tip: totals && 'Tokens of all sessions' + totals}
}))
const multi = computed(() => agents.value.length > 1)

async function logout(m) {
  if (!await confirm(`Log out of ${m.name} on this server? Sessions on the subscription stop ` +
    'working until you log in again.', 'Log out')) return
  const res = await post('logout', {agent: m.id})
  if (res.error) fail(res.error)
}

// The page reconnects when the server is back
async function restart() {
  const busy = state.value.sessions.filter(s => s.state === 'working').map(s => s.title || s.id.slice(0, 8))
  if (!await confirm('Restart the jmpdsk server? Its terminals close; configured ones come back.' +
    (busy.length ? ` These sessions are working and will be stopped: ${busy.join(', ')}.` : ''), 'Restart')) return
  const res = await send('/_restart', {})
  if (res.error) fail(res.error)
}

const timersTip = computed(() => timers.value.map(t => `${t.session}: ${cronText(t.cron)}` +
  (t.next ? `, next in ${until(t.next)}` : '') + `\n  ${t.prompt.split('\n')[0].slice(0, 80)}`).join('\n'))
</script>

<template>
  <header class="usage">
    <template v-for="g in mods" :key="g.m.id">
      <b v-if="multi">{{ g.m.name }}</b>
      <span v-if="g.login" class="login" :title="g.tip">{{ g.login }}
        <template v-if="can(g.m.id, 'login')">
          <button v-if="g.m.login.loggedIn" class="ag-btn" @click="logout(g.m)"><Icon n="logout"/>Log out</button>
          <button v-else class="ag-btn" @click="openDialog(LoginDialog, {agent: g.m.id})"><Icon n="login"/>Log in</button>
        </template></span>
      <span v-for="b in g.bars" :key="b.name" class="use" :title="b.tip">
        <b>{{ b.name }}</b><span class="pg-bar"><i :style="{width: b.p + '%', background: heat(b.p)}"></i></span>
        <span class="ag-mut">{{ b.resets }}</span>
      </span>
      <template v-if="g.m.plan">
        <span v-if="g.bars.length" class="ag-mut">updated {{ ago(g.m.usage.updated) }} ago</span>
        <span v-else class="ag-mut">Plan usage appears when the server has fetched it.</span>
      </template>
    </template>
    <WaitingBanner/>
    <span class="right">
      <button v-if="notifyState === 'default'" class="ag-icon" @click="enableNotify"
        title="Enable notifications: when an agent waits on you and this page is hidden"><Icon n="bell"/></button>
      <span v-if="timers.length" class="timers" :title="timersTip"><Icon n="timer"/>{{ timers.length }}</span>
      <span class="groups" title="Tab groups">
        <button v-for="n in 3" :key="n" :class="{on: layout.groups.length === n}" @click="setGroups(n)">
          <i v-for="k in n" :key="k"></i></button>
      </span>
      <button class="ag-icon" @click="restart" title="Restart server"><Icon n="reload"/></button>
      <button class="ag-icon" @click="openDialog(AppSettingsDialog)" title="Settings"><Icon n="settings"/></button>
    </span>
  </header>
</template>

<style scoped>
.usage { display: flex; flex-wrap: wrap; gap: 6px 24px; align-items: center; padding: .4rem 1rem;
  border-bottom: 1px solid color-mix(in srgb, var(--w-saas) 30%, var(--w-rule));
  background: color-mix(in srgb, var(--w-saas) 10%, var(--w-surface)); font-size: .85rem; }
.use, .login { display: flex; gap: 8px; align-items: center; }
.login .ag-btn { padding: 0 8px; font-size: .8rem; }
.use .pg-bar { width: 10rem; flex: none; }
/* The banner fills its row's room left of the controls, the header's full
   height; with less than its min width it takes the next row */
.ag-banner { flex: 1 0 20rem; min-width: 0; align-self: stretch; margin: -.4rem 0; padding: 0 1rem; }
.right { margin-left: auto; display: flex; gap: 16px; align-items: center; }
.timers { display: flex; gap: 4px; align-items: center; color: var(--w-muted); cursor: default; }
.groups { display: flex; gap: 2px; }
.groups button { display: flex; gap: 2px; width: 26px; height: 20px; padding: 3px; cursor: pointer;
  border: 1px solid var(--w-rule); border-radius: 4px; background: none; }
.groups button.on { border-color: var(--w-saas); }
.groups i { flex: 1; border-radius: 1px; background: var(--w-muted); }
.groups .on i { background: var(--w-saas); }
</style>
