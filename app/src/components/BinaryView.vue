<!-- A file the app does not show: a link to the raw file -->
<script setup>
defineProps({url: String})
</script>

<template>
  <p class="ag-mut bin">Binary file. <a :href="url" target="_blank">Raw file</a></p>
</template>

<style scoped>
.bin { margin: 1rem 1.25rem; }
</style>
