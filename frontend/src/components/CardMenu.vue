<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
defineProps<{ disabled: boolean; showHistory: boolean; allowMove?: boolean }>()
const emit = defineEmits<{ remove: []; history: []; move: [] }>()
const open = ref(false)
const root = ref<HTMLElement | null>(null)
const toggle = ref<HTMLButtonElement | null>(null)
const focusToggle = () => toggle.value?.focus()
defineExpose({ focusToggle })
function choose(action: () => void) {
  open.value = false
  focusToggle()
  action()
}
function outside(event: PointerEvent) {
  if (!root.value?.contains(event.target as Node)) open.value = false
}
function key(event: KeyboardEvent) {
  if (event.key === 'Escape' && open.value) {
    open.value = false
    focusToggle()
  }
}
onMounted(() => {
  document.addEventListener('pointerdown', outside)
  document.addEventListener('keydown', key)
})
onUnmounted(() => {
  document.removeEventListener('pointerdown', outside)
  document.removeEventListener('keydown', key)
})
</script>
<template>
  <div ref="root" class="card-menu">
    <button
      ref="toggle"
      aria-label="More actions"
      :aria-expanded="open"
      :disabled="disabled"
      @click="open = !open"
    >
      ⋯
    </button>
    <div v-if="open" class="card-menu-panel">
      <button v-if="showHistory" @click="choose(() => emit('history'))">Recording history</button>
      <button v-if="allowMove" @click="choose(() => emit('move'))">Move to another lesson…</button>
      <button class="danger" @click="choose(() => emit('remove'))">Delete phrase…</button>
    </div>
  </div>
</template>
