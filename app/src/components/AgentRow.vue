<!-- One tree row: a session, an agent, a session's timers or artifact, or an archived session -->
<script setup>
import {popOut} from '../lib/layout.js'
import {computed} from 'vue'
import {agents, now, waitsOf, ctxPct, lastAction, busyText, can} from '../lib/store.js'
import {ago, kTok, heat} from '../lib/format.js'
import Icon from './Icon.vue'

const props = defineProps({x: Object, sel: Boolean})
const emit = defineEmits(['open', 'act'])
const rm = computed(() => agents.value.some(m => m.actions.length))  // the action column
const tip = computed(() => {
  const st = props.x.status?.at(-1)
  return [props.x.target || busyText(props.x) || lastAction(props.x), st && 'Status: ' + st[1]]
    .filter(Boolean).join('\n')
})
const waits = computed(() => waitsOf(props.x))
const waitTip = computed(() => 'Waiting on you:\n' + waits.value.map(w =>
  (w.target === props.x.id ? '' : w.who + ': ') + (w.tool ? w.text : 'in its terminal: ' + w.text)).join('\n'))
const age = computed(() => (now.value, props.x.busy ? '⏳ ' + ago(props.x.busy) : ago(props.x.last)))
</script>

<template>
  <div class="row" :class="[x.kind, {sel, dim: ['finished', 'ended', 'stopped'].includes(x.st)}]"
      :title="tip" @click="e => e.ctrlKey || e.metaKey ? popOut(x.id) : emit('open', x.id)"
      @auxclick.middle="popOut(x.id)">
    <span class="name"><span v-if="waits.length" class="wait" :title="waitTip"><Icon n="alert"/></span>
      <Icon v-if="x.icon" :n="x.icon"/><span class="txt">{{ x.desc }}</span></span>
    <span v-if="x.st && x.kind !== 'archived'" class="pg-pill" :data-s="x.st">{{ x.st }}</span><span v-else></span>
    <span v-if="x.kind === 'artifact'" class="acts">
      <button v-if="!x.archived" class="ag-icon act" title="Archive"
        @click.stop="emit('act', 'archive', x)"><Icon n="archive"/></button>
      <button v-if="x.archived" class="ag-icon act" title="Restore"
        @click.stop="emit('act', 'restore', x)"><Icon n="restore"/></button>
      <button v-if="x.archived" class="ag-icon act" title="Delete (its files stay)"
        @click.stop="emit('act', 'delete', x)"><Icon n="trash"/></button>
    </span>
    <span v-else class="age" :class="{busy: x.busy}">{{ x.kind === 'timers' ? '' : age }}</span>
    <span v-if="rm" class="acts">
      <button v-if="x.kind === 'session' && can(x.agent, 'archive')" class="ag-icon act" title="Archive"
        @click.stop="emit('act', 'archive', x)"><Icon n="archive"/></button>
      <button v-if="x.kind === 'archived' && can(x.agent, 'restore')" class="ag-icon act" title="Restore"
        @click.stop="emit('act', 'restore', x)"><Icon n="restore"/></button>
      <button v-if="x.kind === 'archived' && can(x.agent, 'delete')" class="ag-icon act" title="Delete"
        @click.stop="emit('act', 'delete', x)"><Icon n="trash"/></button>
    </span>
    <span v-if="x.ctx" class="ag-ctx" :title="`Context ${kTok(x.ctx)} tokens`">
      <i :style="{width: ctxPct(x) + '%', background: heat(ctxPct(x))}"></i></span>
  </div>
</template>

<style scoped>
.row { display: grid; grid-template-columns: 1fr auto 3.2rem; gap: 2px 8px; align-items: center;
  padding: 3px 6px 3px .6rem; border-radius: 4px; cursor: pointer; }
.tree.rm .row { grid-template-columns: 1fr auto 3.2rem 1.4rem; }
.tree.rm .row.archived { grid-template-columns: 1fr auto 3.2rem 2.8rem; }
.row:hover { background: color-mix(in srgb, currentColor 6%, transparent); }
.row.sel { background: color-mix(in srgb, var(--w-saas) 18%, transparent); }
.row.agent, .row.timers, .row.archived, .row.artifact { padding-left: 1.8rem; }
.row.dim { opacity: .7; }
.name { display: flex; align-items: center; gap: 4px; min-width: 0; }
.txt { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.row.session .name, .row.archived .name { font-weight: 600; }
.age { text-align: right; color: var(--w-muted); font-size: .8rem; white-space: nowrap; }
.age.busy, .wait { color: var(--w-warn); }
.act { visibility: hidden; padding: 1px; }
.acts { display: flex; justify-content: end; }
.row:hover .act, .row.sel .act { visibility: visible; }
.ag-ctx { grid-column: 1 / -1; margin-top: -1px; }
</style>
