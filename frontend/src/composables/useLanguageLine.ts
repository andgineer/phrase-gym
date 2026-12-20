import { ref } from 'vue'
import { api } from '../api'
import { cachedRead } from '../readCache'
import {
  languageLine,
  shownLanguages,
  type LanguageLine,
  type LearningLanguage,
} from '../languages'

export type LanguageAction = 'show' | 'hide' | 'delete'

export const languagePath = (language: LearningLanguage, action: LanguageAction) =>
  action === 'delete' ? `/languages/${language}` : `/languages/${language}/${action}`

export async function loadLanguageLine() {
  languageLine.value = await cachedRead<LanguageLine>('/languages', ['settings'])
}

// A Coach result can lead to a hidden or deleted language, which then returns to the line.
export async function showLanguage(language: LearningLanguage) {
  if (shownLanguages.value.includes(language)) return
  languageLine.value = await api<LanguageLine>(languagePath(language, 'show'), { method: 'POST' })
}

export function useLanguageLine() {
  const busy = ref(false)
  const error = ref('')

  // Settings needs current phrase counts to offer deletion.
  async function refresh() {
    const previous = languageLine.value
    try {
      const updated = await api<LanguageLine>('/languages')
      // A language change can finish before this read returns.
      if (languageLine.value === previous) languageLine.value = updated
    } catch (cause) {
      if (languageLine.value !== previous) return
      error.value = String(cause instanceof Error ? cause.message : cause)
    }
  }

  async function change(language: LearningLanguage, action: LanguageAction) {
    if (busy.value) return false
    busy.value = true
    error.value = ''
    try {
      languageLine.value = await api<LanguageLine>(languagePath(language, action), {
        method: action === 'delete' ? 'DELETE' : 'POST',
      })
      return true
    } catch (cause) {
      error.value = String(cause instanceof Error ? cause.message : cause)
      await refresh()
      return false
    } finally {
      busy.value = false
    }
  }

  return { busy, error, refresh, change }
}
