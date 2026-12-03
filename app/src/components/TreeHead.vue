<!-- An expandable tree heading; extra controls go in the slot -->
<script setup>
import Icon from './Icon.vue'
defineProps({open: Boolean, label: String, top: Boolean})
const emit = defineEmits(['toggle'])
</script>

<template>
  <div class="head" :class="{fold: !open, top}" @click="emit('toggle')">
    <Icon n="chev"/><span class="label">{{ label }}</span><span class="extra" @click.stop><slot/></span>
  </div>
</template>

<style scoped>
.head { display: flex; gap: 4px; align-items: center; padding: 3px 4px; cursor: pointer;
  border-radius: 4px; user-select: none; }
.head:hover { background: color-mix(in srgb, currentColor 6%, transparent); }
.head.fold :deep(svg) { transform: rotate(-90deg); }
.head .ic { color: var(--w-muted); }
.label { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.top { font-weight: 700; font-size: .95rem; margin-top: .4rem; }
.head:not(.top) { font-size: .75rem; font-weight: 600; text-transform: uppercase; letter-spacing: .05em;
  color: var(--w-muted); margin-top: .6rem; }
.extra { display: flex; gap: 6px; align-items: center; font-weight: 400; }
</style>
