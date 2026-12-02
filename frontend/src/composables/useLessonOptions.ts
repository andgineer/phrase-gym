import { ref, shallowRef } from 'vue'
import { api } from '../api'
import type { components } from '../api.generated'
import type { LearningLanguage } from '../languages'

export type LessonOption = components['schemas']['LessonOption']

export function useLessonOptions(language: LearningLanguage) {
  const items = shallowRef<LessonOption[] | null>(null)
  const error = ref('')
  let sequence = 0

  async function reload() {
    const request = ++sequence
    try {
      const lessons = await api<LessonOption[]>(`/lessons/destinations?language=${language}`)
      if (request !== sequence) return
      items.value = lessons
      error.value = ''
    } catch (cause) {
      if (request === sequence) error.value = String(cause)
    }
  }

  return { items, error, reload }
}
