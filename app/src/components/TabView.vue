<!-- What a tab shows: a file, a folder, an agent, a session's timers, an artifact, an issue, a new issue's page, a repo's issues, the board, the map, a terminal, or nothing yet -->
<script setup>
import {defineAsyncComponent} from 'vue'
import FileView from './FileView.vue'
import DirView from './DirView.vue'
import AgentView from './AgentView.vue'
import TimersView from './TimersView.vue'
import ArtifactView from './ArtifactView.vue'
import IssueView from './IssueView.vue'
import IssueList from './IssueList.vue'
import BoardView from './BoardView.vue'
const TerminalView = defineAsyncComponent(() => import('./TerminalView.vue'))  // xterm: only when used
const MapView = defineAsyncComponent(() => import('./MapView.vue'))
defineProps({item: String, zoom: {type: Number, default: 1}})  // zoom: lib/zoom.js
</script>

<template>
  <!-- Terminals take the zoom as their font size: CSS zoom breaks xterm's mouse math -->
  <div class="view" :style="{zoom: item?.startsWith('term:') ? 1 : zoom}">
    <FileView v-if="item?.startsWith('file:')" :item="item"/>
    <DirView v-else-if="item?.startsWith('dir:')" :key="item" :item="item"/>
    <TimersView v-else-if="item?.startsWith('timers:')" :id="item"/>
    <ArtifactView v-else-if="item?.startsWith('artifact:')" :id="item.slice(9)"/>
    <IssueView v-else-if="item?.startsWith('issue:')" :id="item.slice(6)"/>
    <IssueView v-else-if="item?.startsWith('issue-new:')" :draft="item.slice(10)"/>
    <IssueList v-else-if="item?.startsWith('issues:')" :repo="item.slice(7)"/>
    <BoardView v-else-if="item === 'board' || item?.startsWith('board:')" :repo="item.slice(6)"/>
    <MapView v-else-if="item === 'map'"/>
    <TerminalView v-else-if="item?.startsWith('term:')" :id="item.slice(5)" :zoom="zoom"/>
    <AgentView v-else-if="item" :id="item"/>
    <p v-else class="ag-mut empty">Pick an agent or a file on the left.</p>
  </div>
</template>

<style scoped>
.view { position: absolute; inset: 0; display: flex; flex-direction: column; }
.empty { margin: 1rem 1.25rem; }
</style>
