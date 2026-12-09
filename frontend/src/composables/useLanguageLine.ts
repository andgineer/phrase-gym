import { ref } from 'vue'
import { api } from '../api'
import { cachedRead } from '../readCache'
import { languageLine, type LanguageLine, type LearningLanguage } from '../languages'

export type LanguageAction = 'show' | 'hide' | 'delete'

export const languagePath = (language: LearningLanguage, action: LanguageAction) =>
  action === 'delete' ? `/languages/${language}` : `/languages/${language}/${action}`

export async function loadLanguageLine() {
  languageLine.value = await cachedRead<LanguageLine>('/languages', ['settings'])
}

export function useLanguageLine() {
  const busy = ref(false)
  const error = ref('')

  // The manager needs current phrase counts to offer deletion.
  async function refresh() {
    try {
      languageLine.value = await api<LanguageLine>('/languages')
    } catch (cause) {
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
