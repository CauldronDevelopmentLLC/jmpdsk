<!-- Take a repo out of the workspace, its folder kept: its issues kept
     (hidden until it's added again) or deleted for good, once the box is
     checked; Export downloads them first.  It removes itself, so an error
     shows here. -->
<script setup>
import {computed, ref} from 'vue'
import {api, exportIssues, projects} from '../lib/issues.js'
import Icon from './Icon.vue'

const props = defineProps({repo: String})
const emit = defineEmits(['done'])
const del = ref(false), sure = ref(false), err = ref(''), busy = ref(false)
const n = computed(() => {
  const c = projects.value.find(p => p.prefix && p.key === props.repo)?.counts
  return c ? c.open + c.closed : 0
})
const issues = computed(() => n.value + (n.value === 1 ? ' issue' : ' issues'))

async function remove() {
  busy.value = true
  const r = await (del.value ? api('/_issues/repos/' + encodeURIComponent(props.repo), 'DELETE')
    : api('/_workspace/repos/remove', 'POST', {name: props.repo}))
  busy.value = false
  err.value = r.error || ''
  if (!r.error) emit('done', r)
}
</script>

<template>
  <form class="ag-form" @submit.prevent="remove">
    <h3>Remove {{ repo }} from the workspace</h3>
    <p>Its folder stays. Its {{ issues }}:</p>
    <label class="opt"><input v-model="del" type="radio" :value="false">Keep, hidden until it's added again</label>
    <label class="opt"><input v-model="del" type="radio" :value="true">Delete, with their threads, projects, labels
      and screenshots</label>
    <label v-if="del" class="opt"><input v-model="sure" type="checkbox">I understand this deletes {{ issues }} for good</label>
    <p v-if="err" class="ag-msg err">{{ err }}</p>
    <div class="ag-btns">
      <button type="button" class="ag-btn" @click="emit('done')"><Icon n="x"/>Cancel</button>
      <button type="button" class="ag-btn" @click="exportIssues(repo)"><Icon n="download"/>Export issues…</button>
      <button class="ag-btn" :class="del ? 'stop' : 'pri'" :disabled="busy || del && !sure"><Icon n="trash"/>{{
        del ? 'Delete' : 'Remove' }}</button>
    </div>
  </form>
</template>

<style scoped>
.ag-form .opt { flex-direction: row; gap: 6px; align-items: center; font-size: inherit; color: inherit; }
</style>
