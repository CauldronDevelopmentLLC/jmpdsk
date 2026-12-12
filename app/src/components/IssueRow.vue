<!-- One issue in the Issues pane: ref, title and state; its work status,
     labels, comments, open questions and a blocked mark under them -->
<script setup>
import Icon from './Icon.vue'
import LabelChip from './LabelChip.vue'
import {stateClass, stateText, workText} from '../lib/issues.js'
defineProps({i: Object, sel: Boolean})
</script>

<template>
  <div class="row" :class="{sel, dim: i.state === 'closed'}" :title="`${i.ref} · ${i.priority}`">
    <span class="ref">{{ i.ref }}</span><span class="txt">{{ i.title }}</span>
    <span class="st" :data-s="stateClass(i)">{{ stateText(i) }}</span>
    <span v-if="workText(i) || i.labels.length || i.comments || i.questions || i.blocked" class="meta">
      <span v-if="workText(i)" class="wk" :data-s="i.status">{{ workText(i) }}</span>
      <span v-if="i.blocked" class="blocked">blocked</span>
      <span v-if="i.questions" class="q" :title="`${i.questions} open question(s)`"><Icon n="alert"/>{{ i.questions }}</span>
      <span v-if="i.comments" :title="`${i.comments} comment(s)`"><Icon n="comment"/>{{ i.comments }}</span>
      <LabelChip v-for="l in i.labels" :key="l" :repo="i.repo" :name="l"/>
    </span>
  </div>
</template>

<style scoped>
.row { display: grid; grid-template-columns: auto 1fr auto; gap: 2px 6px; align-items: center;
  padding: 3px 6px; border-radius: 4px; cursor: pointer; }
.row:hover { background: color-mix(in srgb, currentColor 6%, transparent); }
.row.sel { background: color-mix(in srgb, var(--w-saas) 18%, transparent); }
.row.dim { opacity: .7; }
.ref { color: var(--w-muted); font-size: .8rem; }
.txt { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.meta { grid-column: 2 / -1; display: flex; flex-wrap: wrap; gap: 6px; align-items: center;
  font-size: .75rem; color: var(--w-muted); }
.meta > span { display: inline-flex; gap: 2px; align-items: center; }
.meta :deep(svg) { width: 12px; height: 12px; }
.blocked { color: var(--w-sbx); font-weight: 600; }
.q { color: var(--w-warn); }
</style>
