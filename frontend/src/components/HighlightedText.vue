<script setup lang="ts">
import type { TextPart } from '../studyTypes'

defineProps<{ parts: TextPart[] }>()
</script>

<template>
  <template v-for="(part, index) in parts" :key="index"
    ><mark v-if="part.target">{{ part.text }}</mark
    ><template v-else>{{ part.text }}</template></template
  >
</template>
