<!-- A question to confirm; with value, a line to fill in, which it answers;
     with error or info, a message to close -->
<script setup>
import {ref} from 'vue'
import Icon from './Icon.vue'
const props = defineProps({text: String, ok: String, error: Boolean, info: Boolean, value: String})
const emit = defineEmits(['done'])
const v = ref(props.value)
</script>

<template>
  <form class="ag-form" @submit.prevent="emit('done', value === undefined || v.trim())">
    <p :class="{'ag-msg': error || info, err: error}">{{ text }}</p>
    <input v-if="value !== undefined" v-model="v" required autofocus>
    <div class="ag-btns">
      <button v-if="!error && !info" type="button" class="ag-btn" @click="emit('done')"><Icon n="x"/>Cancel</button>
      <button class="ag-btn pri" :autofocus="value === undefined"><Icon n="check"/>{{ ok }}</button>
    </div>
  </form>
</template>
