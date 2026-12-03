<!-- The left panel: an icon rail switches between Agents (sessions with their
     agents, timers and artifacts, archived sessions; by module when there are
     several; artifacts of no listed session) and Docs (by project) -->
<script setup>
import {computed} from 'vue'
import {state, nodes, workspace, modules, post} from '../lib/store.js'
import {layout, openItem, popOut, selTab, toggle} from '../lib/layout.js'
import {openDialog, confirm, fail} from '../lib/dialog.js'
import TreeHead from './TreeHead.vue'
import AgentRow from './AgentRow.vue'
import Icon from './Icon.vue'
import NewSessionDialog from './NewSessionDialog.vue'

const sel = computed(() => selTab(layout.groups[layout.active] || {tabs: []})?.item)

// Running first, then newest start
const byRun = (a, b) => (b.run - a.run) || (b.started - a.started)

const arts = computed(() => [...nodes.value.values()].filter(x => x.kind === 'artifact'))
const otherArts = computed(() => arts.value.filter(a => !state.value.sessions.some(s => s.id === a.sid)))
const artsOpen = computed(() => layout.open.artifacts !== false)

const sessions = computed(() => state.value.sessions.map(s => {
  const x = nodes.value.get(s.id)
  const agents = s.agents.map(a => nodes.value.get(a.id))
    .filter(a => !layout.hideDone || a.run || a.id === sel.value).sort(byRun)
  const t = nodes.value.get('timers:' + s.id)
  return {x, kids: [...(t ? [t] : []), ...arts.value.filter(a => a.sid === s.id), ...agents]}
}).sort((a, b) => byRun(a.x, b.x)))

const archived = computed(() => (state.value.archived || []).map(a => nodes.value.get(a.id))
  .sort((a, b) => b.last - a.last))

// One group per module; its header only when there are several
const groups = computed(() => modules.value.map(m => ({m, open: layout.open['m:' + m.id] !== false,
  sessions: sessions.value.filter(s => s.x.module === m.id), archived: archived.value.filter(a => a.module === m.id)})))
const multi = computed(() => modules.value.length > 1)
const canNew = computed(() => modules.value.some(m => m.actions.includes('new')))

const rm = computed(() => modules.value.some(m => m.actions.length))
const pane = computed(() => layout.pane || 'agents')  // which list the icon rail shows
const projectOpen = p => layout.open['p:' + p.path] !== false
const toggleProject = p => layout.open['p:' + p.path] = !projectOpen(p)

async function act(a, x) {
  if (a === 'remove') {
    const r = await fetch('/_artifacts/' + encodeURIComponent(x.id.slice(9)), {method: 'DELETE'})
    return r.ok || fail(`${r.status} ${r.statusText}`)
  }
  if (!await confirm(a === 'archive' ? `Archive "${x.desc}"? It moves to ~/.claude/archive.` :
    `Restore "${x.desc}" to ~/.claude/projects?`, a === 'archive' ? 'Archive' : 'Restore')) return
  const r = await post(a, {id: x.id})
  if (r.error) fail(r.error)
}

async function newSession() {
  const f = await openDialog(NewSessionDialog)
  if (!f) return
  const r = await post('new', f)
  if (r.error) return fail(r.error)
  openItem(r.id)
}
</script>

<template>
  <nav class="tree" :class="{rm}">
    <div class="rail">
      <button :class="{on: pane === 'agents'}" title="Agents" @click="layout.pane = 'agents'">
        <Icon n="agent"/></button>
      <button :class="{on: pane === 'docs'}" title="Docs" @click="layout.pane = 'docs'">
        <Icon n="docs"/></button>
    </div>
    <div class="pane-head">
      <span>{{ pane === 'agents' ? 'Agents' : 'Docs' }}</span>
      <span class="tools" v-if="pane === 'agents'">
        <label class="hide"><input v-model="layout.hideDone" type="checkbox"> Hide finished</label>
        <button v-if="canNew" class="ag-icon" title="New session" @click="newSession"><Icon n="add"/></button>
      </span>
    </div>
    <template v-if="pane === 'agents'">
      <template v-for="g in groups" :key="g.m.id">
        <TreeHead v-if="multi" :label="g.m.name" :open="g.open" @toggle="layout.open['m:' + g.m.id] = !g.open"/>
        <template v-if="g.open">
          <template v-for="s in g.sessions" :key="s.x.id">
            <AgentRow :x="s.x" :sel="s.x.id === sel" @open="openItem" @act="act"/>
            <AgentRow v-for="k in s.kids" :key="k.id" :x="k" :sel="k.id === sel" @open="openItem" @act="act"/>
          </template>
          <p v-if="!g.sessions.length" class="ag-mut none">No sessions.</p>
          <template v-if="g.archived.length">
            <TreeHead :label="`Archived ${g.archived.length}`" :open="!!layout.open['archived:' + g.m.id]"
              @toggle="toggle('archived:' + g.m.id)"/>
            <template v-if="layout.open['archived:' + g.m.id]">
              <AgentRow v-for="x in g.archived" :key="x.id" :x="x" :sel="x.id === sel" @open="openItem" @act="act"/>
            </template>
          </template>
        </template>
      </template>
      <template v-if="otherArts.length">
        <TreeHead :label="`Artifacts ${otherArts.length}`" :open="artsOpen" @toggle="layout.open.artifacts = !artsOpen"/>
        <template v-if="artsOpen">
          <AgentRow v-for="x in otherArts" :key="x.id" :x="x" :sel="x.id === sel" @open="openItem" @act="act"/>
        </template>
      </template>
    </template>

    <template v-if="pane === 'docs'">
      <template v-for="p in workspace.docs" :key="p.path">
        <TreeHead :label="p.project" :title="p.path" :open="projectOpen(p)" @toggle="toggleProject(p)"/>
        <template v-if="projectOpen(p)">
          <div v-for="d in p.docs" :key="d.url" class="doc" :class="{sel: 'doc:' + d.url === sel}"
            :title="d.url" @click="e => e.ctrlKey || e.metaKey ? popOut('doc:' + d.url) : openItem('doc:' + d.url)"
            @auxclick.middle="popOut('doc:' + d.url)"><Icon :n="d.url.endsWith('.md') ? 'md' : 'doc'"/><span>{{ d.title }}</span></div>
        </template>
      </template>
      <p v-if="!workspace.docs.length" class="ag-mut none">No docs.</p>
    </template>
  </nav>
</template>

<style scoped>
.tree { box-sizing: border-box; overflow: auto; min-height: 0; padding: 0 .5rem 1rem; font-size: .88rem; }
.rail { position: sticky; top: 0; z-index: 1; display: flex; gap: 4px; align-items: center;
  margin: 0 -.5rem; padding: 6px .5rem; background: var(--w-surface); }
.rail > button { display: grid; place-items: center; width: 32px; height: 28px; border: 0; border-radius: 5px;
  background: none; color: var(--w-muted); cursor: pointer; }
.rail > button:hover { color: var(--w-ink); background: color-mix(in srgb, currentColor 8%, transparent); }
.rail > button.on { color: var(--w-ink); background: color-mix(in srgb, var(--w-saas) 18%, transparent); }
.pane-head { display: flex; align-items: center; gap: 8px; padding: 4px 4px 6px; font-weight: 700; font-size: .95rem; }
.pane-head .tools { margin-left: auto; display: flex; gap: 8px; align-items: center; font-weight: 400; }
.hide { display: flex; gap: 4px; align-items: center; font-size: .8rem; color: var(--w-muted); cursor: pointer; }
.none { margin: .25rem 1.4rem; }
.doc { display: flex; gap: 6px; align-items: center; padding: 3px 6px 3px 1.6rem; border-radius: 4px;
  cursor: pointer; }
.doc .ic { color: var(--w-muted); flex: none; }
.doc span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.doc:hover { background: color-mix(in srgb, currentColor 6%, transparent); }
.doc.sel { background: color-mix(in srgb, var(--w-saas) 18%, transparent); }
</style>
