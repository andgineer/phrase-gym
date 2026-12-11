import { computed, ref } from 'vue'
import type { components } from './api.generated'

export type LearningLanguage = components['schemas']['OpenDaily']['language']
export type LanguageLine = components['schemas']['LanguageLine']

// The server's line is read before any page renders, so every page can name its languages.
export const languageLine = ref<LanguageLine | null>(null)
export const shownLanguages = computed(() => languageLine.value?.shown ?? [])
// The shown languages, then hidden ones that still hold content.
export const listedLanguages = computed(() => languageLine.value?.languages ?? [])
// Every language Coach can voice, by English name.
export const languageCatalog = computed(() => languageLine.value?.catalog ?? [])

export const languageName = (code: string) =>
  languageCatalog.value.find((item) => item.language === code)?.name ?? code
