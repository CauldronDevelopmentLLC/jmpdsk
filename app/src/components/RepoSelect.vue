<!-- A pick of the workspace's repos; with all, "All repos" too, as '' -->
<script setup>
import {repos} from '../lib/issues.js'
defineProps({all: Boolean})
const repo = defineModel()
</script>

<template>
  <select v-model="repo" title="Repo"><option v-if="all" value="">All repos</option>
    <option v-for="r in repos" :key="r.key" :value="r.key">{{ r.key }}</option></select>
</template>
