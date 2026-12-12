<!-- A label of repo as GitHub shows one: its color, its description as the tooltip -->
<script setup>
import {computed} from 'vue'
import {chipStyle, labelOf} from '../lib/issues.js'
const props = defineProps({repo: String, name: String})
const l = computed(() => labelOf(props.repo, props.name))
</script>

<template>
  <span class="lbl" :style="chipStyle(l)" :title="l.description || 'Label ' + name">{{ name }}</span>
</template>

<style scoped>
.lbl { display: inline-block; padding: 0 7px; border-radius: 10px; font-size: .7rem; font-weight: 500;
  line-height: 1.5; white-space: nowrap; vertical-align: 1px; }
</style>
