<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { usePagedList } from '../composables/usePagedList'
import { usePageReturn } from '../composables/usePageReturn'
import LibraryCoach from './LibraryCoach.vue'
import type { PhrasePage, PhraseSummary } from '../libraryTypes'
import type { LearningLanguage } from '../languages'

const props = defineProps<{ language: LearningLanguage; lessonId: string; disabled: boolean }>()
const emit = defineEmits<{ open: [phraseId: string]; coach: [text: string] }>()
const query = defineModel<string>('query', { default: '' })
const searching = computed(() => query.value.trim() !== '')
const phrases = usePagedList<PhraseSummary, PhrasePage>(
  () => {
    const params = new URLSearchParams({ language: props.language })
    if (searching.value) params.set('query', query.value.trim())
    else if (props.lessonId) params.set('lesson_id', props.lessonId)
    return `/phrases?${params}`
  },
  undefined,
  undefined,
  {
    when: () => !searching.value,
    // Coach publishes on its own, so unfinished work keeps this list from being reused.
    until: (page) => (page.coach_pending ? 0 : Infinity),
  },
)
const queryPending = ref(false)
let debounce: number | undefined

watch(query, () => {
  queryPending.value = true
  window.clearTimeout(debounce)
  const current = query.value
  debounce = window.setTimeout(async () => {
    await phrases.reload()
    if (query.value === current) queryPending.value = false
  }, 200)
})
watch(
  () => props.lessonId,
  () => {
    if (!searching.value) void phrases.reload()
  },
)
onMounted(() => void phrases.reload())
usePageReturn(() => (phrases.current() ? undefined : phrases.refresh()))
onUnmounted(() => window.clearTimeout(debounce))
defineExpose({ reload: phrases.reload })
</script>

<template>
  <div class="phrase-finder">
    <div class="phrase-search">
      <span aria-hidden="true">⌕</span>
      <input
        v-model="query"
        type="search"
        aria-label="Search phrases or concepts"
        placeholder="Search phrases or concepts"
      />
    </div>
    <slot v-if="!searching" name="lesson" />
    <p v-if="searching" class="muted">Searching all lessons.</p>
    <ul
      v-if="!queryPending && phrases.items.value.length"
      class="phrase-list library-results"
      aria-label="Phrases"
    >
      <li v-for="(phrase, index) in phrases.items.value" :key="phrase.id">
        <button
          class="phrase-summary"
          :aria-labelledby="`phrase-result-${index} phrase-result-${index}-text`"
          :aria-describedby="`phrase-result-${index}-use phrase-result-${index}-lesson`"
          :disabled="disabled"
          @click="emit('open', phrase.id)"
        >
          <strong :id="`phrase-result-${index}`" :lang="language">{{ phrase.target }}</strong>
          <span
            v-if="phrase.text !== phrase.target"
            :id="`phrase-result-${index}-text`"
            :lang="language"
            >{{ phrase.text }}</span
          >
          <span :id="`phrase-result-${index}-use`" class="purpose"
            >Used for: {{ phrase.usage_contexts.join(' · ') }}</span
          >
          <span :id="`phrase-result-${index}-lesson`" class="muted">{{ phrase.lesson_title }}</span>
        </button>
      </li>
    </ul>
    <p
      v-else-if="
        (searching || lessonId) &&
        !queryPending &&
        phrases.loaded.value &&
        !phrases.loading.value &&
        !phrases.error.value
      "
      class="muted"
      role="status"
    >
      {{ searching ? 'Not in your Library yet.' : 'No phrases in this lesson' }}
    </p>
    <LibraryCoach
      v-if="
        searching &&
        !queryPending &&
        phrases.loaded.value &&
        !phrases.loading.value &&
        !phrases.error.value
      "
      :text="query.trim()"
      @coach="emit('coach', $event)"
      :has-results="phrases.items.value.length > 0"
    />
    <button
      v-if="!queryPending && phrases.nextOffset.value !== null"
      :disabled="!phrases.canLoadMore.value"
      @click="phrases.more"
    >
      More
    </button>
    <p v-if="phrases.error.value" role="alert" class="error">{{ phrases.error.value }}</p>
  </div>
</template>
