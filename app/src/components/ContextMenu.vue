<!-- A context menu at (x, y) in the window: items [icon, label, action,
     keep]; an action closes it unless keep.  A press elsewhere, Esc or
     leaving the window closes it too. -->
<script setup>
import {onBeforeUnmount} from 'vue'
import Icon from './Icon.vue'

defineProps({x: Number, y: Number, items: Array})
const emit = defineEmits(['close'])
const close = () => emit('close')
const esc = e => e.key === 'Escape' && close()
const on = [['pointerdown', close], ['keydown', esc], ['blur', close]]
on.forEach(a => addEventListener(...a))
onBeforeUnmount(() => on.forEach(a => removeEventListener(...a)))
const run = ([, , f, keep]) => {
  if (!keep) close()
  f()
}
</script>

<template>
  <div class="menu" :style="{left: x + 'px', top: y + 'px'}" @pointerdown.stop @contextmenu.prevent>
    <button v-for="it in items" :key="it[1]" @click="run(it)"><Icon :n="it[0]"/>{{ it[1] }}</button>
  </div>
</template>

<style scoped>
.menu { position: fixed; z-index: 50; display: flex; flex-direction: column; padding: 4px 0; min-width: 12rem;
  background: var(--w-surface); border: 1px solid var(--w-rule); border-radius: 6px;
  box-shadow: 0 4px 16px rgb(0 0 0 / .18); font-size: .85rem; }
.menu button { display: flex; gap: 8px; align-items: center; padding: 4px 12px; border: 0; background: none;
  color: var(--w-ink); font: inherit; text-align: left; cursor: pointer; }
.menu button:hover { background: color-mix(in srgb, var(--w-saas) 14%, transparent); }
</style>
