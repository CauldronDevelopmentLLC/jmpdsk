<!-- A vertical drag handle; emits the horizontal movement in px -->
<script setup>
const emit = defineEmits(['move'])
let x

function down(e) {
  x = e.clientX
  e.target.setPointerCapture(e.pointerId)
  document.body.classList.add('dragging')
}
function move(e) {
  if (x == null) return
  emit('move', e.clientX - x)
  x = e.clientX
}
function up() {
  x = null
  document.body.classList.remove('dragging')
}
</script>

<template>
  <div class="grip" @pointerdown="down" @pointermove="move" @pointerup="up" @pointercancel="up"></div>
</template>

<style scoped>
.grip { flex: none; width: 5px; margin: 0 -2px; z-index: 2; cursor: col-resize; position: relative; }
.grip::after { content: ""; position: absolute; inset: 0 2px; background: var(--w-rule); }
.grip:hover::after, body.dragging .grip::after { inset: 0 1px; background: var(--w-saas); }
</style>
