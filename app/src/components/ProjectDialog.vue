<!-- A project of repo: a new one under parent, or project's.  It saves itself,
     so an error (a taken key, a bad one) shows here with the form kept.  No
     title: the key is the title, and follows it.  The repo itself takes only
     a title, description and doc (a page's URL path, /<repo>/<path>); the
     rest is the workspace's. -->
<script setup>
import {computed, ref} from 'vue'
import {projects, projectOptions, projectTree, saveProject} from '../lib/issues.js'
import {lists, load} from '../lib/files.js'
import Icon from './Icon.vue'

const props = defineProps({repo: String, project: String, parent: String})
const emit = defineEmits(['done'])
const STATES = ['', 'paused', 'stopped', 'report', 'idea']
const old = projects.value.find(p => p.repo === props.repo && p.key === props.project)
const isRepo = props.project === props.repo
const f = ref({key: '', parent: props.parent || props.repo, title: '', body: '', doc: '', state: '', next: '',
  ...old && Object.fromEntries(Object.entries(old).map(([k, v]) => [k, v ?? ''])),
  ...old?.title === old?.key && {title: ''}})
const err = ref(''), busy = ref(false)

// A project can't go under itself or its own
const parents = computed(() => {
  const inside = new Set(props.project ? [props.project, ...projectTree(props.project).map(t => t.p.key)] : [])
  return projectOptions(props.repo).filter(o => !inside.has(o[0]))
})
// Its repo's pages for the doc
if (!lists[props.repo]) load(props.repo)
const docList = computed(() => (lists[props.repo]?.files || []).filter(p => /\.(html?|md)$/.test(p)).map(p => `/${props.repo}/${p}`))

async function save() {
  const keys = isRepo ? ['title', 'body', 'doc'] : ['key', 'parent', 'title', 'body', 'doc', 'state', 'next']
  const d = Object.fromEntries(keys.map(k => [k, f.value[k].trim() || null]))
  busy.value = true
  const r = await saveProject(props.repo, props.project, d)
  busy.value = false
  err.value = r.error || ''
  if (!r.error) emit('done', r)
}
</script>

<template>
  <form class="ag-form" @submit.prevent="save">
    <h3>{{ project ? 'Edit project' : 'New project' }}</h3>
    <div class="row">
      <label v-if="!isRepo" class="key">Key<input v-model="f.key" required :autofocus="!project"></label>
      <label>Title<input v-model="f.title" :placeholder="f.key" :autofocus="!!project"></label>
    </div>
    <label v-if="!isRepo">Parent<select v-model="f.parent">
      <option v-for="[k, t] in parents" :key="k" :value="k">{{ t }}</option></select></label>
    <label>Description<textarea v-model="f.body" rows="5"></textarea></label>
    <label>Doc<input v-model="f.doc" list="project-docs" :placeholder="`/${repo}/docs/plan.html`"></label>
    <datalist id="project-docs"><option v-for="u in docList" :key="u" :value="u"/></datalist>
    <div v-if="!isRepo" class="row">
      <label class="key">State<select v-model="f.state">
        <option v-for="s in STATES" :key="s" :value="s">{{ s || 'none' }}</option></select></label>
      <label>Next<input v-model="f.next"></label>
    </div>
    <p v-if="err" class="ag-msg err">{{ err }}</p>
    <div class="ag-btns">
      <button type="button" class="ag-btn" @click="emit('done')"><Icon n="x"/>Cancel</button>
      <button class="ag-btn pri" :disabled="busy"><Icon :n="project ? 'check' : 'add'"/>{{ project ? 'Save' : 'Create' }}</button>
    </div>
  </form>
</template>

<style scoped>
.row { display: flex; gap: 10px; }
.row label { flex: 1; }
.row .key { flex: 0 0 9rem; }
textarea { resize: vertical; }
/* The open list takes the theme's colors, not the browser's */
option { color: var(--w-ink); background: var(--w-surface); }
</style>
