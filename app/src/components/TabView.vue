<!-- What a tab shows: a doc, an agent, a session's timers, an artifact, or nothing yet -->
<script setup>
import DocView from './DocView.vue'
import AgentView from './AgentView.vue'
import TimersView from './TimersView.vue'
import ArtifactView from './ArtifactView.vue'
defineProps({item: String})
</script>

<template>
  <div class="view">
    <DocView v-if="item?.startsWith('doc:')" :url="item.slice(4)"/>
    <TimersView v-else-if="item?.startsWith('timers:')" :id="item"/>
    <ArtifactView v-else-if="item?.startsWith('artifact:')" :id="item.slice(9)"/>
    <AgentView v-else-if="item" :id="item"/>
    <p v-else class="ag-mut empty">Pick an agent or a doc on the left.</p>
  </div>
</template>

<style scoped>
.view { position: absolute; inset: 0; display: flex; flex-direction: column; }
.empty { margin: 1rem 1.25rem; }
</style>
