<script setup>
import I from '../lib/icons.js'
defineProps({n: String})
</script>

<template><span class="ic" v-html="I[n]"></span></template>
