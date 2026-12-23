<!-- jmpdsk's settings, a page each -->
<script setup>
import {shallowRef} from 'vue'
import Icon from './Icon.vue'
import MacrosPage from './MacrosPage.vue'
import SitesPage from './SitesPage.vue'

const emit = defineEmits(['done'])
const pages = [{name: 'Macros', is: MacrosPage}, {name: 'Sites', is: SitesPage}]
const page = shallowRef(pages[0])
</script>

<template>
  <div class="ag-form settings">
    <h3>Settings</h3>
    <div class="cols">
      <nav><button v-for="p in pages" :key="p.name" :class="{on: p === page}" @click="page = p">{{ p.name }}</button></nav>
      <component :is="page.is"/>
    </div>
    <div class="ag-btns"><button class="ag-btn" @click="emit('done')"><Icon n="x"/>Close</button></div>
  </div>
</template>

<style scoped>
.settings { width: min(90vw, 48rem); }
.cols { display: grid; grid-template-columns: 8rem minmax(0, 1fr); gap: 16px; min-height: 20rem; align-items: start; }
nav { display: flex; flex-direction: column; gap: 2px; }
nav button { padding: 4px 10px; border: 0; border-radius: 4px; background: none; color: inherit; font: inherit;
  font-size: .88rem; text-align: left; cursor: pointer; }
nav button:hover, nav .on { background: color-mix(in srgb, var(--w-saas) 14%, transparent); }
</style>
