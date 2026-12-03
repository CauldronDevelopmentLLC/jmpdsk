<script setup>
defineProps({src: String})
const emit = defineEmits(['done'])
</script>

<template><img alt="" :src="src" @click="emit('done')"></template>
