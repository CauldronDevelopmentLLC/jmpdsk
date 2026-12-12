<!-- A picker's list (lib/picker.js) above its text box; the box's parent is positioned -->
<script setup>
defineProps({p: Object})
</script>

<template>
  <div v-if="p.hits.length" class="ag-pop ac">
    <button v-for="(h, i) in p.hits" :key="h.key" :class="{sel: i === p.sel}"
        @mousedown.prevent="p.pick(h)" @mousemove="p.sel = i">
      <b>{{ h.b }}</b> {{ h.t }} <span v-if="h.m" class="ag-mut">{{ h.m }}</span>
      <span v-if="h.s" class="pg-pill" :data-s="h.s">{{ h.s }}</span>
      <div v-if="h.d" class="ag-od">{{ h.d }}</div>
    </button>
  </div>
</template>
