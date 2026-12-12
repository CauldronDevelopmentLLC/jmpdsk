<!-- AskUserQuestion's questions, to answer or, readonly, with ask: its
     answers and notes.  Several go one at a time, under tabs -->
<script setup>
import {computed, nextTick, reactive, ref} from 'vue'
import {inline} from '../lib/format.js'
import Icon from './Icon.vue'

const props = defineProps({input: Object, ask: Object, readonly: Boolean, busy: Boolean})
const emit = defineEmits(['submit'])
const qs = computed(() => props.input.questions)
const done = computed(() => props.readonly)

// Per question: picked labels, the other answer (on: picked) and notes; from ask if given
const ans = reactive(qs.value.map(q => {
  const a = props.ask?.answers?.[q.question], parts = a ? a.split(', ') : []
  const picks = parts.filter(p => q.options.some(o => o.label === p))
  const other = parts.filter(p => !picks.includes(p)).join(', ')
  return {picks, other, on: !!other, notes: props.ask?.annotations?.[q.question]?.notes || ''}
}))
const msg = ref(''), others = ref([])
const many = computed(() => qs.value.length > 1)
const step = ref(0)  // the question shown
const value = n => [...ans[n].picks, ans[n].on && ans[n].other.trim()].filter(Boolean).join(', ')
const go = n => {step.value = Math.max(0, Math.min(n, qs.value.length - 1)); msg.value = ''}

function pick(n, label) {
  if (done.value) return
  const s = ans[n], i = s.picks.indexOf(label)
  if (qs.value[n].multiSelect) i < 0 ? s.picks.push(label) : s.picks.splice(i, 1)
  else {
    s.picks = [label]
    s.on = false
    if (many.value) go(n + 1)
  }
}

// Other opens its text box; in a single choice, instead of an option
async function pickOther(n) {
  if (done.value) return
  const s = ans[n]
  s.on = !s.on || !qs.value[n].multiSelect
  if (!qs.value[n].multiSelect) s.picks = []
  await nextTick()
  if (s.on) others.value.find(e => e.dataset.n == n)?.focus()
}

// 1-9 pick an option (one past the last: Other), the arrows move between
// questions; not while typing
function key(e) {
  if (done.value || e.target.matches('input, textarea') || e.ctrlKey || e.metaKey || e.altKey) return
  const n = step.value, o = qs.value[n].options, i = e.key - 1
  if (o[i]) pick(n, o[i].label)
  else if (i === o.length) pickOther(n)
  else if (e.key === 'ArrowLeft') go(n - 1)
  else if (e.key === 'ArrowRight') go(n + 1)
  else return
  e.preventDefault()
}

// The notes box grows with its text
function grow(e) {
  e.target.style.height = 'auto'
  e.target.style.height = e.target.scrollHeight + 2 + 'px'
}

function submit() {
  const answers = {}, notes = {}, missing = qs.value.findIndex((q, n) => !value(n))
  if (missing >= 0) {
    go(missing)
    return msg.value = 'Answer every question.'
  }
  qs.value.forEach((q, n) => {
    answers[q.question] = value(n)
    if (ans[n].notes.trim()) notes[q.question] = ans[n].notes.trim()
  })
  emit('submit', {answers, notes})
}

defineExpose({msg})
</script>

<template>
  <div class="ag-ask" :class="{done}" tabindex="0" @keydown="key">
    <nav v-if="many" class="tabs">
      <button v-for="(q, n) in qs" :key="n" :class="{on: step === n, ok: value(n)}" @click="go(n)">
        <span v-if="value(n)">✓ </span>{{ q.header || 'Question ' + (n + 1) }}</button>
    </nav>
    <section v-for="(q, n) in qs" v-show="!many || step === n" :key="n" class="ag-q">
      <div v-if="q.header && !many" class="ag-chip">{{ q.header }}</div>
      <div class="ag-qt"><span v-html="inline(q.question)"></span>
        <span v-if="q.multiSelect" class="ag-mut"> Select all that apply</span></div>
      <div class="opts">
        <div v-for="o in q.options" :key="o.label" class="opt" @click="pick(n, o.label)">
          <span class="mark" :class="[q.multiSelect ? 'check' : 'radio', {on: ans[n].picks.includes(o.label)}]"></span>
          <div><div class="ag-ol">{{ o.label }}</div>
            <div v-if="o.description" class="ag-od" v-html="inline(o.description)"></div>
            <pre v-if="o.preview">{{ o.preview }}</pre></div>
        </div>
        <div v-if="!done || ans[n].on" class="opt" @click="pickOther(n)">
          <span class="mark" :class="[q.multiSelect ? 'check' : 'radio', {on: ans[n].on}]"></span>
          <div class="grow"><div class="ag-ol">Other</div>
            <div v-if="done" class="ag-od">{{ ans[n].other }}</div>
            <input v-else-if="ans[n].on" ref="others" v-model="ans[n].other" :data-n="n"
              placeholder="Type your answer…" @click.stop></div>
        </div>
      </div>
      <div v-if="done && ans[n].notes" class="ag-note"><b>Notes</b> {{ ans[n].notes }}</div>
      <div v-if="done && !value(n)" class="ag-mut">Not answered.</div>
      <textarea v-if="!done" v-model="ans[n].notes" class="notes" rows="1" placeholder="Notes (optional)"
        @input="grow"></textarea>
    </section>
    <div v-if="!done" class="ag-btns"><span class="ag-mut">{{ msg }}</span>
      <button v-if="many && step < qs.length - 1" class="ag-btn" @click="go(step + 1)"><Icon n="next"/>Next</button>
      <button class="ag-btn pri" :disabled="busy" @click="submit"><Icon n="send"/>Submit</button>
    </div>
  </div>
</template>

<style scoped>
.ag-ask:focus { outline: 0; }
.tabs { display: flex; gap: 14px; margin-bottom: -.5rem; border-bottom: 1px solid var(--w-rule); }
.tabs button { padding: 4px 2px; border: 0; border-bottom: 2px solid transparent; margin-bottom: -1px;
  background: none; font-size: .85rem; font-weight: 500; cursor: pointer; white-space: nowrap; }
.tabs .ok { color: var(--w-muted); font-weight: 400; }
.tabs .on { border-bottom-color: var(--w-saas); }
.tabs button:hover { opacity: .8; }
.opts { display: flex; flex-direction: column; gap: 2px; }
.opt { display: flex; gap: 10px; align-items: flex-start; padding: 6px 8px; border-radius: 4px; cursor: pointer; }
.opt:hover { background: var(--w-sunk); }
.done .opt { cursor: default; }
.done .opt:hover { background: none; }
.mark { flex: none; display: grid; place-items: center; width: 16px; height: 16px; margin-top: 2px;
  box-sizing: border-box; border: 1.5px solid var(--w-muted); }
.mark.radio { border-radius: 50%; }
.mark.check { border-radius: 3px; }
.mark.on { background: var(--w-saas); border-color: var(--w-saas); }
.mark.radio.on::after { content: ""; width: 6px; height: 6px; border-radius: 50%; background: var(--w-surface); }
.mark.check.on::after { content: "✓"; color: var(--w-surface); font-size: 11px; font-weight: 700; line-height: 1; }
.opt pre { margin: 6px 0 0; white-space: pre-wrap; }
.grow { flex: 1; }
.grow input { width: 100%; box-sizing: border-box; margin-top: 4px; }
.notes { width: 100%; box-sizing: border-box; resize: vertical; overflow: hidden; }
.ag-btns { margin-top: 0; }
</style>
