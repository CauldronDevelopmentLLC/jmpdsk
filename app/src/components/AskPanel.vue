<!-- An open question or tool approval of a session or agent, inline in its log;
     a prompt only its terminal can answer (no tool) just shows -->
<script setup>
import {computed, reactive, ref} from 'vue'
import {answer} from '../lib/store.js'
import {inline, summary, toolInput} from '../lib/format.js'
import Icon from './Icon.vue'

const props = defineProps({a: Object})
const qs = computed(() => props.a.tool === 'AskUserQuestion' && props.a.input?.questions)
// Per question: picked labels, the other answer and notes
const ans = reactive((qs.value || []).map(() => ({picks: [], other: '', notes: ''})))
const fold = ref(false), busy = ref(false), msg = ref(''), reason = ref('')
const title = computed(() => qs.value ? qs.value.map(q => q.header || q.question).join(' · ') :
  props.a.title || summary(props.a.tool, props.a.input))
const view = computed(() => toolInput(props.a.tool, props.a.input))

function pick(n, label) {
  const s = ans[n], i = s.picks.indexOf(label)
  if (qs.value[n].multiSelect) i < 0 ? s.picks.push(label) : s.picks.splice(i, 1)
  else {s.picks = [label]; s.other = ''}
}

// Typing an other answer picks it; in a single choice, instead of an option
function other(n) {
  if (!qs.value[n].multiSelect && ans[n].other.trim()) ans[n].picks = []
}

async function reply(body) {
  busy.value = true
  const r = await answer({id: props.a.id, ...body})
  if (r.error) {msg.value = r.error; busy.value = false}
}

function submit() {
  const answers = {}, notes = {}
  qs.value.forEach((q, n) => {
    const v = [...ans[n].picks, ans[n].other.trim()].filter(Boolean)
    if (v.length) answers[q.question] = v.join(', ')
    if (ans[n].notes.trim()) notes[q.question] = ans[n].notes.trim()
  })
  if (Object.keys(answers).length < qs.value.length) return msg.value = 'Answer every question.'
  reply({answers, notes})
}
</script>

<template>
  <div class="askp" :class="{fold}">
    <div class="head" @click="fold = !fold">
      <span class="chev"><Icon n="chev"/></span><b>{{ qs ? 'Question' : a.tool ? a.tool + '?' : 'Waiting' }}</b>
      <span class="ag-mut">{{ title }}</span>
      <button v-if="a.tool" class="ag-icon" :title="qs ? 'Decline' : 'Deny'" :disabled="busy"
        @click.stop="reply({deny: true})"><Icon n="x"/></button>
    </div>
    <div v-if="!fold" class="body">
      <div v-if="qs" class="ag-ask">
        <section v-for="(q, n) in qs" :key="n" class="ag-q">
          <div v-if="q.header" class="ag-chip">{{ q.header }}</div>
          <div class="ag-qt"><span v-html="inline(q.question)"></span>
            <span v-if="q.multiSelect" class="ag-mut"> Select all that apply</span></div>
          <div v-for="(o, i) in q.options" :key="o.label" class="ag-opt"
              :class="{pick: ans[n].picks.includes(o.label)}" @click="pick(n, o.label)">
            <span class="ag-n">{{ i + 1 }}</span>
            <div><div class="ag-ol">{{ o.label }}</div>
              <div v-if="o.description" class="ag-od" v-html="inline(o.description)"></div>
              <pre v-if="o.preview">{{ o.preview }}</pre></div>
          </div>
          <label class="ag-opt other" :class="{pick: ans[n].other.trim()}"><span class="ag-n">✎</span>
            <input v-model="ans[n].other" placeholder="Other" @input="other(n)"></label>
          <textarea v-model="ans[n].notes" class="notes" rows="1" placeholder="Notes (optional)"></textarea>
        </section>
      </div>
      <p v-else-if="!a.tool" class="ag-mut">Only its terminal can answer this.</p>
      <template v-else>
        <pre v-if="view.sh" class="ag-sh" v-html="view.sh"></pre>
        <pre v-if="view.body">{{ view.body }}</pre>
      </template>
      <div v-if="a.tool" class="ag-btns"><span class="ag-mut">{{ msg }}</span>
        <button v-if="qs" class="ag-btn pri" :disabled="busy" @click="submit">Submit</button>
        <template v-else>
          <input v-model="reason" class="reason" placeholder="Reason to deny (optional)">
          <button class="ag-btn" :disabled="busy" @click="reply({deny: true, message: reason.trim()})">Deny</button>
          <button class="ag-btn pri" :disabled="busy" @click="reply({})">Allow</button>
        </template>
      </div>
    </div>
  </div>
</template>

<style scoped>
.askp { margin: 10px 0; border: 1px solid var(--w-saas); border-radius: 6px; background: var(--w-surface);
  font-size: .9rem; }
.head { display: flex; gap: 8px; align-items: center; padding: 6px 8px 6px 10px; cursor: pointer; }
.head .ag-mut { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.chev { display: inline-grid; color: var(--w-muted); }
.fold .chev :deep(svg) { transform: rotate(-90deg); }
.body { padding: 2px 14px 12px; }
.ag-opt { cursor: pointer; }
.ag-opt:not(.pick):hover { border-color: color-mix(in srgb, var(--w-saas) 50%, var(--w-rule)); }
.other input { flex: 1; border: 0; padding: 0; outline: 0; background: none; font-size: .9rem; }
.notes { width: 100%; box-sizing: border-box; resize: vertical; }
.reason { flex: 0 1 16rem; }
</style>
