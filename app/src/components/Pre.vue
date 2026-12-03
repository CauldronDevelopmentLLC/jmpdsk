<!-- A <pre> cut at MAX characters, with a button for the rest -->
<script setup>
import {computed, ref} from 'vue'
import {esc, linkImages} from '../lib/format.js'

const MAX = 3000
const props = defineProps({text: String, err: Boolean})
const all = ref(props.text.length <= MAX)
const html = computed(() => linkImages(esc(all.value ? props.text : props.text.slice(0, MAX) + '…')))
</script>

<template>
  <pre :class="{err}" v-html="html"></pre>
  <button v-if="!all" class="ag-more" @click="all = true">Show all {{ text.length }} characters</button>
</template>
