import { ref, shallowRef } from 'vue'
import { api } from '../api'
import type { components } from '../api.generated'
import type { LearningLanguage } from '../languages'

export type LessonOption = components['schemas']['LessonOption']

export function useLessonOptions(language: LearningLanguage) {
  const items = shallowRef<LessonOption[] | null>(null)
  const error = ref('')
  let sequence = 0
  let latest: Promise<LessonOption[] | undefined>

  function reload() {
    latest = load()
    return latest
  }

  async function load(): Promise<LessonOption[] | undefined> {
    const request = ++sequence
    try {
      const lessons = await api<LessonOption[]>(`/lessons/destinations?language=${language}`)
      if (request !== sequence) return latest
      items.value = lessons
      error.value = ''
      return lessons
    } catch (cause) {
      if (request !== sequence) return latest
      error.value = String(cause)
    }
  }

  return { items, error, reload }
}
