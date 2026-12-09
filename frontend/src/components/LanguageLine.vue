<script setup lang="ts">
import { nextTick, onMounted, ref, watch } from 'vue'
import LanguageManager from './LanguageManager.vue'
import { languageName, shownLanguages, type LearningLanguage } from '../languages'

const props = defineProps<{ language: LearningLanguage }>()
const emit = defineEmits<{ select: [language: LearningLanguage] }>()
const managing = ref(false)
const buttons = ref<HTMLElement | null>(null)

// Scrolls only the line, so a selected language past the phone edge stays visible.
async function revealSelected() {
  await nextTick()
  const line = buttons.value
  const selected = line?.querySelector<HTMLElement>('[aria-current="true"]')
  if (!line || !selected) return
  const start = selected.offsetLeft - line.offsetLeft
  if (start < line.scrollLeft) line.scrollLeft = start
  else if (start + selected.offsetWidth > line.scrollLeft + line.clientWidth)
    line.scrollLeft = start + selected.offsetWidth - line.clientWidth
}
onMounted(revealSelected)
watch(() => [props.language, shownLanguages.value], revealSelected)
</script>

<template>
  <div class="language-line">
    <nav ref="buttons" class="language-tabs" aria-label="Learning language">
      <button
        v-for="code in shownLanguages"
        :key="code"
        class="eyebrow"
        :aria-current="code === language ? 'true' : undefined"
        @click="emit('select', code)"
      >
        {{ languageName(code) }}
      </button>
    </nav>
    <button
      class="language-manage"
      aria-label="Manage languages"
      aria-haspopup="dialog"
      title="Manage languages"
      @click="managing = true"
    >
      ⋯
    </button>
    <LanguageManager :open="managing" @close="managing = false" />
  </div>
</template>
