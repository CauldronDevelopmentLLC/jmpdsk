<!-- AskUserQuestion with its answers: chosen options marked, any other
     answer and the owner's notes -->
<script setup>
import {inline} from '../lib/format.js'

const props = defineProps({input: Object, ask: Object})
const answer = q => props.ask?.answers?.[q.question]
const picked = (q, l) => {
  const a = answer(q)
  return a != null && (a === l || a.split(', ').includes(l))
}
const other = q => {
  const a = answer(q)
  return a != null && !(q.options || []).some(o => picked(q, o.label)) ? a : ''
}
</script>

<template>
  <div class="ag-ask">
    <section v-for="q in input.questions" :key="q.question" class="ag-q">
      <div v-if="q.header" class="ag-chip">{{ q.header }}</div>
      <div class="ag-qt"><span v-html="inline(q.question)"></span>
        <span v-if="q.multiSelect" class="ag-mut"> Select all that apply</span></div>
      <div v-for="(o, i) in q.options" :key="o.label" class="ag-opt" :class="{pick: picked(q, o.label)}">
        <span class="ag-n">{{ i + 1 }}</span>
        <div><div class="ag-ol">{{ o.label }}</div>
          <div v-if="o.description" class="ag-od" v-html="inline(o.description)"></div>
          <pre v-if="o.preview">{{ o.preview }}</pre></div>
      </div>
      <div v-if="other(q)" class="ag-opt pick"><span class="ag-n">✎</span>
        <div><div class="ag-ol">Other</div><div class="ag-od">{{ other(q) }}</div></div></div>
      <div v-if="ask?.annotations?.[q.question]?.notes" class="ag-note">
        <b>Notes</b> {{ ask.annotations[q.question].notes }}</div>
      <div v-if="answer(q) == null" class="ag-mut">Not answered yet.</div>
    </section>
  </div>
</template>
