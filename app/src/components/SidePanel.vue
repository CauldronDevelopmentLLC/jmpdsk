<!-- The left panel: an icon rail switches between Agents (sessions with their
     agents, timers and artifacts, archived artifacts and sessions; by agent
     when there are several; artifacts of no listed session), Files (each
     repo's, with a filter), Issues and Terminals -->
<script setup>
import {computed, ref} from 'vue'
import {state, nodes, agents, can, newSession, post, send} from '../lib/store.js'
import {layout, openItem, popOut, selTab, toggle} from '../lib/layout.js'
import {confirm, fail, openDialog, tell} from '../lib/dialog.js'
import ContextMenu from './ContextMenu.vue'
import ImportSessionsDialog from './ImportSessionsDialog.vue'
import TreeHead from './TreeHead.vue'
import AgentRow from './AgentRow.vue'
import Icon from './Icon.vue'
import IssuesPane from './IssuesPane.vue'
import FilesPane from './FilesPane.vue'
import TerminalsPane from './TerminalsPane.vue'
import {newIssue, waitCount} from '../lib/issues.js'
import {addRepo, refresh} from '../lib/files.js'
import {newTerminal} from '../lib/terminal.js'

const sel = computed(() => selTab(layout.groups[layout.active] || {tabs: []})?.item)

// Running first, then newest start
const byRun = (a, b) => (b.run - a.run) || (b.started - a.started)

const arts = computed(() => [...nodes.value.values()].filter(x => x.kind === 'artifact'))
// Artifacts in use, and archived ones apart
const split = l => ({live: l.filter(a => !a.archived), old: l.filter(a => a.archived)})
const otherArts = computed(() => split(arts.value.filter(a => !state.value.sessions.some(s => s.id === a.sid))))
const artsOpen = computed(() => layout.open.artifacts !== false)

const sessions = computed(() => state.value.sessions.map(s => {
  const x = nodes.value.get(s.id)
  const subs = s.agents.map(a => nodes.value.get(a.id))
    .filter(a => !layout.hideDone || a.run || a.id === sel.value).sort(byRun)
  const t = nodes.value.get('timers:' + s.id), a = split(arts.value.filter(a => a.sid === s.id))
  return {x, kids: [...(t ? [t] : []), ...a.live, ...subs], old: a.old}
}).sort((a, b) => byRun(a.x, b.x)))

const archived = computed(() => (state.value.archived || []).map(a => nodes.value.get(a.id))
  .sort((a, b) => b.last - a.last))

// One group per agent; its header only when there are several
const groups = computed(() => agents.value.map(m => ({m, open: layout.open['m:' + m.id] !== false,
  sessions: sessions.value.filter(s => s.x.agent === m.id), archived: archived.value.filter(a => a.agent === m.id)})))
const multi = computed(() => agents.value.length > 1)
const canNew = computed(() => agents.value.some(m => m.actions.includes('new')))
const canImport = computed(() => agents.value.some(m => m.actions.includes('import')))

const rm = computed(() => agents.value.some(m => m.actions.length))
// Which list the icon rail shows (Files was Docs)
const pane = computed(() => layout.pane === 'docs' ? 'files' : layout.pane || 'agents')

async function act(a, x) {
  if (x.kind === 'artifact') {
    const id = x.id.slice(9), r = await (a === 'delete'
      ? fetch('/_artifacts/' + encodeURIComponent(id), {method: 'DELETE'})
      : fetch('/_artifacts/' + a, {method: 'POST', body: JSON.stringify({id})}))
    return r.ok || fail(`${r.status} ${r.statusText}`)
  }
  if (!await confirm(...{archive: [`Archive "${x.desc}"? It moves to ~/.claude/archive.`, 'Archive'],
    restore: [`Restore "${x.desc}" to ~/.claude/projects?`, 'Restore'],
    delete: [`Delete "${x.desc}" for good? Its transcript and subagents are deleted.`, 'Delete']}[a])) return
  const r = await post(a, {id: x.id})
  if (r.error) fail(r.error)
}

// Right-click a session, live or archived: Export
const menu = ref(null)
function openMenu(e, x) {
  if (!can(x.agent, 'export')) return
  e.preventDefault()
  menu.value = {x: e.clientX, y: e.clientY, items: [['download', 'Export', () => exportSession(x)]]}
}

// A session with its subagents as a .tar.gz (jmpdsk session export), downloaded
async function exportSession(x) {
  const r = await fetch('/_remote/export?' + new URLSearchParams({agent: x.agent, ids: x.id}))
  if (!r.ok) return fail((await r.json().catch(() => ({}))).error || `${r.status} ${r.statusText}`)
  const a = Object.assign(document.createElement('a'), {download: `session-${x.id.slice(0, 8)}.tar.gz`,
    href: URL.createObjectURL(await r.blob())})
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 1e4)
}

// Sessions of an export, in the folder given or where they were
async function importSessions() {
  const f = await openDialog(ImportSessionsDialog)
  if (!f) return
  const r = await send('/_remote/import?' + new URLSearchParams(f.cwd ? {cwd: f.cwd} : {}), f.file)
  if (r.error) return fail(r.error)
  tell([`Imported ${r.sessions.length} sessions:`, ...r.sessions.map(s => s.title || s.id),
    ...r.artifacts.length ? ['Artifacts:', ...r.artifacts.map(a => `${a.title}: ${a.at}${a.kept ? ' (kept)' : ''}`)] : [],
    ...r.skipped.length ? ['Skipped:', ...r.skipped.map(a => `${a.title}: ${a.why}`)] : []].join('\n'))
}


</script>

<template>
  <nav class="tree" :class="{rm}">
    <div class="rail">
      <button :class="{on: pane === 'agents'}" title="Agents" @click="layout.pane = 'agents'">
        <Icon n="agent"/></button>
      <button :class="{on: pane === 'files'}" title="Files" @click="layout.pane = 'files'">
        <Icon n="docs"/></button>
      <button :class="{on: pane === 'issues'}" title="Issues" @click="layout.pane = 'issues'">
        <Icon n="issue"/><b v-if="waitCount" class="badge" title="Open questions and issues ready for review">{{ waitCount }}</b></button>
      <button :class="{on: pane === 'terminals'}" title="Terminals" @click="layout.pane = 'terminals'">
        <Icon n="terminal"/></button>
    </div>
    <div class="pane-head">
      <span>{{ {agents: 'Agents', files: 'Files', issues: 'Issues', terminals: 'Terminals'}[pane] }}</span>
      <span class="tools" v-if="pane === 'agents'">
        <label class="hide"><input v-model="layout.hideDone" type="checkbox"> Hide finished</label>
        <button v-if="canImport" class="ag-icon" title="Import sessions…" @click="importSessions"><Icon n="upload"/></button>
        <button v-if="canNew" class="ag-icon" title="New session" @click="newSession()"><Icon n="add"/></button>
      </span>
      <span class="tools" v-if="pane === 'files'">
        <label class="hide" title="Ignored files too"><input v-model="layout.allFiles" type="checkbox"> All files</label>
        <button class="ag-icon" title="Map of the code" @click="openItem('map')"><Icon n="map"/></button>
        <button class="ag-icon" title="Add repo" @click="addRepo"><Icon n="add"/></button>
        <button class="ag-icon" title="Refresh" @click="refresh"><Icon n="reload"/></button></span>
      <span class="tools" v-if="pane === 'issues'">
        <button class="ag-icon" title="New issue" @click="newIssue(sel?.startsWith('issues:') ? sel.slice(7) : undefined)"><Icon n="add"/></button></span>
      <span class="tools" v-if="pane === 'terminals'">
        <button class="ag-icon" title="New terminal" @click="newTerminal"><Icon n="add"/></button></span>
    </div>
    <template v-if="pane === 'agents'">
      <template v-for="g in groups" :key="g.m.id">
        <TreeHead v-if="multi" :label="g.m.name" :open="g.open" @toggle="layout.open['m:' + g.m.id] = !g.open"/>
        <template v-if="g.open">
          <template v-for="s in g.sessions" :key="s.x.id">
            <AgentRow :x="s.x" :sel="s.x.id === sel" @open="openItem" @act="act" @contextmenu="openMenu($event, s.x)"/>
            <AgentRow v-for="k in s.kids" :key="k.id" :x="k" :sel="k.id === sel" @open="openItem" @act="act"/>
            <template v-if="s.old.length">
              <TreeHead class="sub" :label="`Archived ${s.old.length}`" :open="!!layout.open['aa:' + s.x.id]"
                @toggle="toggle('aa:' + s.x.id)"/>
              <template v-if="layout.open['aa:' + s.x.id]">
                <AgentRow v-for="k in s.old" :key="k.id" :x="k" :sel="k.id === sel" @open="openItem" @act="act"/>
              </template>
            </template>
          </template>
          <p v-if="!g.sessions.length" class="ag-mut none">No sessions.</p>
          <template v-if="g.archived.length">
            <TreeHead :label="`Archived ${g.archived.length}`" :open="!!layout.open['archived:' + g.m.id]"
              @toggle="toggle('archived:' + g.m.id)"/>
            <template v-if="layout.open['archived:' + g.m.id]">
              <AgentRow v-for="x in g.archived" :key="x.id" :x="x" :sel="x.id === sel" @open="openItem" @act="act"
                @contextmenu="openMenu($event, x)"/>
            </template>
          </template>
        </template>
      </template>
      <template v-if="otherArts.live.length || otherArts.old.length">
        <TreeHead :label="`Artifacts ${otherArts.live.length}`" :open="artsOpen" @toggle="layout.open.artifacts = !artsOpen"/>
        <template v-if="artsOpen">
          <AgentRow v-for="x in otherArts.live" :key="x.id" :x="x" :sel="x.id === sel" @open="openItem" @act="act"/>
          <template v-if="otherArts.old.length">
            <TreeHead class="sub" :label="`Archived ${otherArts.old.length}`" :open="!!layout.open['aa:']"
              @toggle="toggle('aa:')"/>
            <template v-if="layout.open['aa:']">
              <AgentRow v-for="x in otherArts.old" :key="x.id" :x="x" :sel="x.id === sel" @open="openItem" @act="act"/>
            </template>
          </template>
        </template>
      </template>
    </template>

    <FilesPane v-if="pane === 'files'" :sel="sel"/>
    <IssuesPane v-if="pane === 'issues'" :sel="sel"/>
    <TerminalsPane v-if="pane === 'terminals'" :sel="sel"/>
    <ContextMenu v-if="menu" :x="menu.x" :y="menu.y" :items="menu.items" @close="menu = null"/>
  </nav>
</template>

<style scoped>
.tree { box-sizing: border-box; overflow: auto; min-height: 0; padding: 0 .5rem 1rem; font-size: .88rem; }
.rail { position: sticky; top: 0; z-index: 1; display: flex; gap: 4px; align-items: center;
  margin: 0 -.5rem; padding: 6px .5rem; background: var(--w-surface); }
.rail > button { position: relative; display: grid; place-items: center; width: 32px; height: 28px; border: 0; border-radius: 5px;
  background: none; color: var(--w-muted); cursor: pointer; }
.rail > button:hover { color: var(--w-ink); background: color-mix(in srgb, currentColor 8%, transparent); }
.rail > button.on { color: var(--w-ink); background: color-mix(in srgb, var(--w-saas) 18%, transparent); }
.badge { position: absolute; top: -2px; right: -4px; min-width: 14px; padding: 0 3px; box-sizing: border-box;
  border-radius: 7px; font-size: .65rem; line-height: 14px; color: var(--w-surface); background: var(--w-warn); }
.pane-head { display: flex; align-items: center; gap: 8px; padding: 4px 4px 6px; font-weight: 700; font-size: .95rem; }
.pane-head .tools { margin-left: auto; display: flex; gap: 8px; align-items: center; font-weight: 400; }
.hide { display: flex; gap: 4px; align-items: center; font-size: .8rem; color: var(--w-muted); cursor: pointer; }
.none { margin: .25rem 1.4rem; }
.tree .head.sub { padding-left: 1.6rem; margin-top: .2rem; }
</style>
