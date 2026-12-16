<script setup lang="ts">
import { useId } from 'vue'

defineProps<{ title: string; description: string }>()
const headingId = useId()
</script>

<template>
  <section class="card settings-panel" :aria-labelledby="headingId">
    <header class="settings-header">
      <h2 :id="headingId">{{ title }}</h2>
      <p class="muted settings-description">{{ description }}</p>
    </header>
    <slot />
  </section>
</template>
