<script setup>
import Icon from './Icon.vue'
defineProps({text: String, ok: String, error: Boolean})
const emit = defineEmits(['done'])
</script>

<template>
  <form class="ag-form" @submit.prevent="emit('done', true)">
    <p :class="{'ag-msg err': error}">{{ text }}</p>
    <div class="ag-btns">
      <button v-if="!error" type="button" class="ag-btn" @click="emit('done')"><Icon n="x"/>Cancel</button>
      <button class="ag-btn pri" autofocus><Icon n="check"/>{{ ok }}</button>
    </div>
  </form>
</template>
