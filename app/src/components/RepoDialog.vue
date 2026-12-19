<!-- Add a repo: a folder beside the workspace file that isn't one yet, with
     its issue prefix (default its initials) and sites; with repo, change
     those of a repo.  It saves itself, so an error (a taken prefix) shows here
     with the form kept. -->
<script setup>
import {computed, ref} from 'vue'
import {send} from '../lib/store.js'
import Icon from './Icon.vue'

const props = defineProps({repo: Object})  // {key, prefix, sites} of /_workspace: edit it
const emit = defineEmits(['done'])
const folders = ref(null), f = ref({name: '', prefix: '', sites: ''}), err = ref(''), busy = ref(false)
const initials = s => s.split(/[^A-Za-z0-9]+/).filter(Boolean).map(w => w[0]).join('').toUpperCase()
const newPrefix = computed(() => f.value.prefix.trim().toUpperCase() || initials(f.value.name))
const {repo} = props
if (repo) {
  folders.value = [repo.key]
  f.value = {name: repo.key, prefix: repo.prefix === initials(repo.key) ? '' : repo.prefix, sites: repo.sites.join(', ')}
} else fetch('/_workspace/folders').then(r => r.json()).then(r => {
  folders.value = r.folders
  f.value.name = r.folders[0] || ''
}).catch(e => err.value = e.message)

async function save() {
  const {name, prefix, sites} = f.value
  busy.value = true
  const r = await send('/_workspace/repos/' + (repo ? 'edit' : 'add'), {name,
    prefix: prefix.trim().toUpperCase() || null, sites: sites.split(',').map(s => s.trim()).filter(Boolean)})
  busy.value = false
  err.value = r.error || ''
  if (!r.error) emit('done', r)
}
</script>

<template>
  <form class="ag-form" @submit.prevent="save">
    <h3>{{ repo ? 'Repo ' + repo.key : 'Add repo' }}</h3>
    <p v-if="folders && !folders.length" class="ag-mut">No folders beside the workspace file that aren't repos.</p>
    <template v-else>
      <div class="row">
        <label>Folder<select v-model="f.name" required autofocus :disabled="!!repo">
          <option v-for="d in folders" :key="d" :value="d">{{ d }}</option></select></label>
        <label class="key">Issue prefix<input v-model="f.prefix" :placeholder="initials(f.name)"></label>
      </div>
      <label>Sites<input v-model="f.sites" placeholder="example.org, localhost:3000"></label>
      <p v-if="repo && newPrefix !== repo.prefix" class="ag-msg err">Its issues are renamed: {{ repo.prefix }}-12
        becomes {{ newPrefix }}-12. References to {{ repo.prefix }}-12 in old text and commits won't follow.</p>
    </template>
    <p v-if="err" class="ag-msg err">{{ err }}</p>
    <div class="ag-btns">
      <button type="button" class="ag-btn" @click="emit('done')"><Icon n="x"/>Cancel</button>
      <button class="ag-btn pri" :disabled="busy || !folders?.length"><template v-if="repo"><Icon n="check"/>Save</template>
        <template v-else><Icon n="add"/>Add</template></button>
    </div>
  </form>
</template>

<style scoped>
.row { display: flex; gap: 10px; }
.row label { flex: 1; }
.row .key { flex: 0 0 9rem; }
/* The open list takes the theme's colors, not the browser's */
option { color: var(--w-ink); background: var(--w-surface); }
</style>
