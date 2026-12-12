<!-- An image file, at most its natural size, on a checkerboard for transparency -->
<script setup>
defineProps({url: String})
</script>

<template>
  <div class="img"><img :src="url" alt=""></div>
</template>

<style scoped>
.img { flex: 1; overflow: auto; display: grid; place-items: center; padding: 1rem; background: var(--w-sunk); }
img { max-width: 100%; max-height: 100%; background: repeating-conic-gradient(#8882 0 25%, transparent 0 50%) 0 0 / 16px 16px; }
</style>
