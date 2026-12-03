<script setup>
import {ref} from 'vue'
defineProps({src: String})
const emit = defineEmits(['done'])
const failed = ref(false)
const path = src => decodeURIComponent(src.split('path=')[1] || src)
</script>

<template>
  <p v-if="failed" class="ag-msg err img-err" @click="emit('done')">
    Can't show this image: {{ path(src) }} is gone or outside the folders jmpdsk may serve.</p>
  <img v-else alt="" :src="src" @click="emit('done')" @error="failed = true">
</template>

<style scoped>
.img-err { margin: 1rem 1.25rem; max-width: 40rem; }
</style>
