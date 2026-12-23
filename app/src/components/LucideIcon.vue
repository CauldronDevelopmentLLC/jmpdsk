<!-- Any Lucide icon, by its Lucide name; Icon.vue has the app's own -->
<script setup>
import sprite from '../icons/lucide/sprite.svg?url'
defineProps({n: String})
</script>

<template>
  <span class="ic"><svg fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
    <use :href="`${sprite}#${n}`"/></svg></span>
</template>
