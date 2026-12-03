<!-- An artifact an agent published: a proxied web server in a frame; a file
     or folder like a doc (markdown rendered, reloaded when it changes) -->
<script setup>
import {computed} from 'vue'
import {artifacts} from '../lib/store.js'
import DocView from './DocView.vue'

const props = defineProps({id: String})
const a = computed(() => artifacts.value?.find(a => a.id === props.id))
</script>

<template>
  <iframe v-if="a?.kind === 'proxy'" :src="a.url"></iframe>
  <DocView v-else-if="a" :key="a.url" :url="a.url"/>
  <p v-else-if="artifacts" class="ag-mut gone">Removed.</p>
</template>

<style scoped>
iframe { flex: 1; width: 100%; border: 0; background: var(--w-surface); color-scheme: auto; }
.gone { margin: 1rem 1.25rem; }
</style>
