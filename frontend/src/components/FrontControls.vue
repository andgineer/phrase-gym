<script setup lang="ts">
defineProps<{ disabled: boolean }>()
defineEmits<{ reveal: [] }>()
</script>
<template>
  <div class="card-controls front-controls">
    <button class="primary" :disabled="disabled" @click="$emit('reveal')">
      <svg
        class="audio-icon"
        aria-hidden="true"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="2"
      >
        <path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12Z" />
        <circle cx="12" cy="12" r="3" />
      </svg>
      Reveal
    </button>
  </div>
</template>
