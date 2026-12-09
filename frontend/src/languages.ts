import { computed, ref } from 'vue'
import type { components } from './api.generated'

export type LearningLanguage = components['schemas']['OpenDaily']['language']
export type LanguageLine = components['schemas']['LanguageLine']

// The server's line is read before any page renders, so every page can name its languages.
export const languageLine = ref<LanguageLine | null>(null)
export const shownLanguages = computed(() => languageLine.value?.shown ?? [])
export const supportedLanguages = computed(() => languageLine.value?.languages ?? [])

export const languageName = (code: string) =>
  supportedLanguages.value.find((item) => item.language === code)?.name ?? code
