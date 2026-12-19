<!-- A repo's projects, like its labels: the tree with open counts; a new
     one, an edit (ProjectDialog, in place of the list); a delete asks
     first, here: its issues and subprojects go to its parent. -->
<script setup>
import {computed, ref} from 'vue'
import {projects, projectTree, saveProject} from '../lib/issues.js'
import Icon from './Icon.vue'
import ProjectDialog from './ProjectDialog.vue'

const props = defineProps({repo: String})
const emit = defineEmits(['done'])
const tree = computed(() => projectTree(props.repo))
const titleOf = key => projects.value.find(p => p.repo === props.repo && p.key === key)?.title
// The project dialog's props, when open; the key to delete
const ed = ref(null), del = ref(null), err = ref(''), busy = ref(false)
function edit(p) {
  ed.value = p ? {repo: props.repo, project: p.key} : {repo: props.repo}
  err.value = ''
}
async function remove() {
  busy.value = true
  const r = await saveProject(props.repo, del.value)
  busy.value = false
  err.value = r.error || ''
  if (!r.error) del.value = null
}
</script>

<template>
  <ProjectDialog v-if="ed" v-bind="ed" @done="ed = null"/>
  <div v-else class="ag-form projects">
    <h3>Projects · {{ repo }}<button class="ag-btn" @click="edit()"><Icon n="add"/>New project</button></h3>
    <p v-if="err" class="ag-msg err">{{ err }}</p>
    <div class="rows">
      <div v-for="{p, d} in tree" :key="p.key" class="row">
        <span :style="{paddingLeft: d + 'rem'}">{{ p.title }} <span v-if="p.title !== p.key" class="ag-mut">{{ p.key }}</span></span>
        <span class="ag-mut n">{{ p.counts.open || '' }}</span>
        <span v-if="del === p.key" class="btns">Delete it? Its issues and subprojects go to {{ titleOf(p.parent) }}.
          <button class="ag-btn" @click="del = null"><Icon n="x"/>Cancel</button>
          <button class="ag-btn stop" :disabled="busy" @click="remove"><Icon n="trash"/>Delete</button></span>
        <span v-else class="btns"><button class="ag-btn" @click="edit(p)"><Icon n="edit"/>Edit</button>
          <button class="ag-btn" @click="del = p.key"><Icon n="trash"/>Delete</button></span>
      </div>
      <p v-if="!tree.length" class="ag-mut">No projects.</p>
    </div>
    <div class="ag-btns"><button class="ag-btn" @click="emit('done')"><Icon n="x"/>Close</button></div>
  </div>
</template>

<style scoped>
.projects { width: min(90vw, 48rem); }
h3 { display: flex; justify-content: space-between; align-items: center; }
.rows { border: 1px solid var(--w-rule); border-radius: 6px; max-height: 60vh; overflow: auto; }
.rows > p { margin: 0; padding: 1rem; }
.row { display: grid; grid-template-columns: minmax(0, 1fr) 2rem auto; gap: 10px; align-items: center;
  padding: 8px 12px; border-top: 1px solid var(--w-rule); font-size: .85rem; }
.row:first-child { border-top: 0; }
.n { text-align: right; }
.btns { display: flex; gap: 6px; align-items: center; justify-content: flex-end; }
</style>
