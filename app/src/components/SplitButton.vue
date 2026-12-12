<!-- A button with a menu of the ways it can go, like GitHub's Close issue: the
     menu picks one (v-model), the button (the slot) does it.  Arrows move in
     the menu; Escape or a click outside closes it. -->
<script setup>
import {nextTick, onBeforeUnmount, ref} from 'vue'
import Icon from './Icon.vue'

defineProps({items: Array, disabled: Boolean})  // [{v, t, d, n}]: value, text, description, icon
const v = defineModel()
const emit = defineEmits(['click'])
const open = ref(false), el = ref(), tg = ref(), menu = ref()

const outside = e => !el.value.contains(e.target) && close()
function toggle() {
  open.value = !open.value
  if (!open.value) return close()
  document.addEventListener('mousedown', outside)
  nextTick(() => menu.value.querySelector('[aria-checked=true]')?.focus())
}
function close() {
  open.value = false
  document.removeEventListener('mousedown', outside)
}
onBeforeUnmount(close)
const esc = e => open.value && (e.stopPropagation(), close(), tg.value.focus())
function pick(k) {
  v.value = k
  close()
  tg.value.focus()
}
function move(d) {
  const l = [...menu.value.children]
  l.at((l.indexOf(document.activeElement) + d) % l.length).focus()
}
</script>

<template>
  <span ref="el" class="sb" @keydown.esc="esc">
    <button type="button" class="ag-btn" :disabled="disabled" @click="emit('click')"><slot/></button><button
      ref="tg" type="button" class="ag-btn tg" :disabled="disabled" aria-haspopup="menu" :aria-expanded="open"
      title="More options" @click="toggle"><Icon n="chev"/></button>
    <div v-if="open" ref="menu" class="menu" role="menu" @keydown.down.prevent="move(1)" @keydown.up.prevent="move(-1)">
      <button v-for="i in items" :key="i.v" type="button" role="menuitemradio" :aria-checked="i.v === v"
        @click="pick(i.v)"><Icon n="check" class="on"/><Icon :n="i.n"/><span><b>{{ i.t }}</b>
        <span v-if="i.d" class="ag-mut">{{ i.d }}</span></span></button>
    </div>
  </span>
</template>

<style scoped>
.sb { position: relative; display: inline-flex; }
.sb > .ag-btn:first-child { border-radius: 5px 0 0 5px; }
.tg { padding: 4px 6px; margin-left: -1px; border-radius: 0 5px 5px 0; }
.menu { position: absolute; bottom: 100%; right: 0; z-index: 5; width: 18rem; margin-bottom: 4px; padding: 4px 0;
  border: 1px solid var(--w-rule); border-radius: 6px; background: var(--w-surface);
  box-shadow: 0 4px 16px rgb(0 0 0 / .15); }
.menu button { display: flex; gap: 8px; align-items: start; width: 100%; padding: 6px 10px; border: 0;
  background: none; color: var(--w-ink); font: inherit; font-size: .85rem; text-align: left; cursor: pointer; }
.menu button:is(:hover, :focus-visible) { outline: 0; background: color-mix(in srgb, var(--w-saas) 14%, transparent); }
.menu .ic { margin-top: 1px; }
.menu .on { visibility: hidden; }
.menu [aria-checked=true] .on { visibility: visible; }
.menu b { font-weight: 600; }
.menu .ag-mut { display: block; font-size: .78rem; }
</style>
