<script setup lang="ts">
defineProps<{ text: string; hasResults: boolean }>()
const emit = defineEmits<{ coach: [text: string] }>()
</script>

<template>
  <div class="library-coach">
    <button
      :class="hasResults ? 'quiet coach-search-link' : 'primary coach-search-button'"
      @click="emit('coach', text)"
    >
      <template v-if="hasResults">Not it? Send “{{ text }}” to Coach</template>
      <template v-else><span aria-hidden="true">＋ </span>Send “{{ text }}” to Coach</template>
    </button>
  </div>
</template>
