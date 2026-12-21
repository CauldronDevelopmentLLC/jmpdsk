<!-- An open question or tool approval of a session or agent, inline in its log;
     a prompt only its terminal can answer (no tool) just shows.  Only the
     chevron folds it; folded, it keeps the answers given so far -->
<script setup>
import {computed, ref} from 'vue'
import {answer} from '../lib/store.js'
import {summary, toolInput} from '../lib/format.js'
import Icon from './Icon.vue'
import Questions from './Questions.vue'

const props = defineProps({a: Object})
const qs = computed(() => props.a.tool === 'AskUserQuestion' && props.a.input?.questions)
const fold = ref(false), busy = ref(false), msg = ref(''), reason = ref(''), form = ref()
const title = computed(() => qs.value ? qs.value.map(q => q.header || q.question).join(' · ') :
  props.a.title || summary(props.a.tool, props.a.input))
const view = computed(() => toolInput(props.a.tool, props.a.input))

async function reply(body) {
  busy.value = true
  const r = await answer({id: props.a.id, ...body})
  if (r.error) {
    if (form.value) form.value.msg = r.error
    else msg.value = r.error
    busy.value = false
  }
}
</script>

<template>
  <div class="askp" :class="{fold}">
    <div class="head">
      <button class="ag-icon chev" :title="fold ? 'Expand' : 'Collapse'" @click="fold = !fold"><Icon n="chev"/></button><b>{{ qs ? 'Question' : a.tool ? a.tool + '?' : 'Waiting' }}</b>
      <span class="ag-mut">{{ title }}</span>
      <button v-if="a.tool" class="ag-icon" :title="qs ? 'Decline' : 'Deny'" :disabled="busy"
        @click.stop="reply({deny: true})"><Icon n="x"/></button>
    </div>
    <div v-show="!fold" class="body">
      <Questions v-if="qs" ref="form" :input="a.input" :busy="busy" @submit="reply"/>
      <p v-else-if="!a.tool" class="ag-mut">Only its terminal can answer this.</p>
      <template v-else>
        <pre v-if="view.sh" class="ag-sh" v-html="view.sh"></pre>
        <pre v-if="view.body">{{ view.body }}</pre>
        <div class="ag-btns"><span class="ag-mut">{{ msg }}</span>
          <input v-model="reason" class="reason" placeholder="Reason to deny (optional)">
          <button class="ag-btn" :disabled="busy" @click="reply({deny: true, message: reason.trim()})"><Icon n="deny"/>Deny</button>
          <button class="ag-btn pri" :disabled="busy" @click="reply({})"><Icon n="check"/>Allow</button>
        </div>
      </template>
    </div>
  </div>
</template>

<style scoped>
.askp { margin: 10px 0; border: 1px solid var(--w-saas); border-radius: 6px; background: var(--w-surface);
  font-size: .9rem; }
.head { display: flex; gap: 8px; align-items: center; padding: 6px 8px 6px 6px; }
.head .ag-mut { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.chev { color: var(--w-muted); }
.fold .chev :deep(svg) { transform: rotate(-90deg); }
.body { padding: 2px 14px 12px; }
.reason { flex: 0 1 16rem; }
</style>
