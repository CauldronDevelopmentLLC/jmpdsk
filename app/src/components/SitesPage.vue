<!-- The outside sites HTML pages may load from, by page; each can be taken back -->
<script setup>
import {computed, ref} from 'vue'
import {send, settings} from '../lib/store.js'
import Icon from './Icon.vue'

const err = ref('')
const rows = computed(() => Object.entries(settings.value.sites || {}).flatMap(([p, l]) => l.map(s => [p, s])))
async function remove(p, s) {
  const {sites} = settings.value, r = await send('/_settings', {sites: {...sites, [p]: sites[p].filter(x => x !== s)}})
  err.value = r.error || ''
  if (!r.error) settings.value = r
}
</script>

<template>
  <div class="sites">
    <p class="ag-mut">HTML pages are sandboxed. These may load from the sites you allowed.</p>
    <p v-if="err" class="ag-msg err">{{ err }}</p>
    <div class="rows">
      <div v-for="[p, s] in rows" :key="p + ' ' + s" class="row"><span :title="p">{{ p }}</span><span>{{ s === '*' ? 'Any site' : s }}</span>
        <button class="ag-btn" @click="remove(p, s)"><Icon n="trash"/>Remove</button></div>
      <p v-if="!rows.length" class="ag-mut">No sites allowed.</p>
    </div>
  </div>
</template>

<style scoped>
.sites { display: flex; flex-direction: column; gap: 10px; font-size: .85rem; }
.rows { border: 1px solid var(--w-rule); border-radius: 6px; max-height: 65vh; overflow: auto; }
.rows > p { padding: 1rem; }
.rows > * + * { border-top: 1px solid var(--w-rule); }
.row { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) auto; gap: 10px; align-items: center; padding: 8px 12px; }
.row span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
</style>
