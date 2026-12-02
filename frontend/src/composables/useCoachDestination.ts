import { computed, onMounted, ref, watch } from 'vue'
import { useDeletionRefresh } from '../libraryDeletion'
import type { components } from '../api.generated'
import type { LearningLanguage } from '../languages'
import { useLessonOptions } from './useLessonOptions'
import { usePageReturn } from './usePageReturn'

type Submission = components['schemas']['CoachSubmission']
type Destination = components['schemas']['CoachRequest']['destination']
export const newLesson = '#new'

export function useCoachDestination(language: LearningLanguage) {
  const lessons = useLessonOptions(language)
  const storageKey = `phrase-gym:coach-lesson:${language}`
  const selected = ref('')
  const name = ref('')

  function remember(id: string) {
    localStorage.setItem(storageKey, id)
    selected.value = id
  }

  watch(lessons.items, (options) => {
    if (!options || selected.value === newLesson) return
    const preferred = selected.value || localStorage.getItem(storageKey)
    selected.value = options.find((lesson) => lesson.id === preferred)?.id ?? options[0]?.id ?? ''
  })
  watch(selected, (id) => {
    if (id && id !== newLesson) localStorage.setItem(storageKey, id)
  })
  const creating = computed(() => !lessons.items.value?.length || selected.value === newLesson)
  const destination = computed<Destination | null>(() => {
    if (!lessons.items.value) return null
    if (creating.value) return name.value.trim() ? { kind: 'new', name: name.value.trim() } : null
    return selected.value ? { kind: 'existing', lesson_id: selected.value } : null
  })

  async function accepted(saved: Submission, submitted: Destination) {
    const id = saved.lesson_id
    if (submitted.kind !== 'new' || !id) return
    // Any list started before the send could omit the lesson the server just saved.
    const fresh = lessons.reload()
    if (saved.outcome === 'saved') {
      lessons.items.value = [
        { id, title: submitted.name, source_label: '' },
        ...(lessons.items.value ?? []).filter((lesson) => lesson.id !== id),
      ]
      remember(id)
      name.value = ''
      return
    }

    // A retry can acknowledge a created lesson after its original response was lost.
    const options = await fresh
    if (options?.some((lesson) => lesson.id === id && lesson.title === submitted.name)) {
      remember(id)
      name.value = ''
    }
  }

  usePageReturn(lessons.reload)
  useDeletionRefresh(lessons.reload)
  onMounted(lessons.reload)
  return { ...lessons, selected, name, creating, destination, accepted }
}
