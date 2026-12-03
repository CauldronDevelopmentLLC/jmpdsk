<!-- A tool call: one summary line, expanding to its input and results.
     AskUserQuestion's header opens the questions and answers in a dialog. -->
<script setup>
import {openDialog} from '../lib/dialog.js'
import Pre from './Pre.vue'
import QuestionsDialog from './QuestionsDialog.vue'

const props = defineProps({e: Object})
const showAsk = () => openDialog(QuestionsDialog, {input: props.e.input, ask: props.e.ask})
</script>

<template>
  <details>
    <summary v-if="e.k === 'ask'">AskUserQuestion:
      <a class="ag-asklink" href="#" @click.prevent="showAsk">{{ e.label }}</a></summary>
    <summary v-else v-html="e.head"></summary>
    <pre v-if="e.sh" class="ag-sh" v-html="e.sh"></pre>
    <Pre v-if="e.body" :text="e.body"/>
    <Pre v-for="(r, i) in e.results" :key="i" :text="r.text" :err="r.err"/>
  </details>
</template>
