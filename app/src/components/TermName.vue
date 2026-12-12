<!-- Renaming a terminal in place: Enter or leaving saves, Escape cancels.
     Empty: the shell's title again. -->
<script setup>
import {onMounted, ref} from 'vue'
import {ownName, rename, shellTitle} from '../lib/terminal.js'

const props = defineProps({id: String})
const emit = defineEmits(['done'])
const el = ref(), name = ref(ownName(props.id))
let over = false
function done(save) {
  if (over) return
  over = true
  if (save && name.value.trim() !== ownName(props.id)) rename(props.id, name.value)
  emit('done')
}
onMounted(() => {el.value.focus(); el.value.select()})
</script>

<template>
  <input ref="el" v-model="name" class="tn" :placeholder="shellTitle(id)" @click.stop @dblclick.stop
    @keydown.enter="done(true)" @keydown.esc.stop="done(false)" @blur="done(true)">
</template>

<style scoped>
.tn { flex: 1; min-width: 0; padding: 0 4px; font: inherit; color: var(--w-ink); background: var(--w-surface);
  border: 1px solid var(--w-saas); border-radius: 3px; }
</style>
