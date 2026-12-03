<!-- Settings for messages sent from this browser -->
<script setup>
import OptsPicker from './OptsPicker.vue'
defineProps({module: String, model: String})
const emit = defineEmits(['done'])
</script>

<template>
  <form class="ag-form" @submit.prevent="emit('done')">
    <h3>Message settings</h3>
    <OptsPicker :module="module" :model="model"/>
    <div class="ag-btns"><button class="ag-btn pri">Done</button></div>
  </form>
</template>
