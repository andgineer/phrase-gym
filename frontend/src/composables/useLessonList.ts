import { computed, watch, type Ref } from 'vue'
import type { LearningLanguage } from '../languages'
import type { LessonChoice, LessonPage } from '../libraryTypes'
import { usePagedList } from './usePagedList'

const pageSize = 20
type Known = { firstPage: Set<string>; chosen: LessonChoice | null }
// Outlives the picker, which every tab switch mounts anew.
const known = new Map<LearningLanguage, Known>()

// The unfiltered first page names most choices; a lesson beyond it is asked for by its ID.
export function useLessonList(
  language: LearningLanguage,
  query: Ref<string>,
  selected: Ref<string>,
) {
  const filter = () => query.value.trim()
  const memory = known.get(language) ?? { firstPage: new Set<string>(), chosen: null }
  known.set(language, memory)
  const lessons = usePagedList<LessonChoice, LessonPage>(
    () => {
      const params = new URLSearchParams({ language, query: filter() })
      if (selected.value && (filter() || !memory.firstPage.has(selected.value)))
        params.set('lesson_id', selected.value)
      return `/lessons?${params}`
    },
    pageSize,
    undefined,
    { when: () => !filter() },
  )

  const current = computed(() => {
    const id = selected.value
    if (!id) return null
    const named = [lessons.page.value?.selected, ...lessons.items.value, memory.chosen]
    return named.find((lesson) => lesson?.id === id) ?? null
  })
  watch(current, (lesson) => {
    if (lesson) memory.chosen = lesson
  })

  async function reload(refresh = false) {
    const wanted = selected.value
    const filtered = filter()
    const page = await (refresh ? lessons.refresh() : lessons.reload())
    if (!page) return
    const ids = lessons.items.value.map(({ id }) => id)
    // Lessons are listed oldest first, so a new one never pushes another off this page.
    if (!filtered) memory.firstPage = new Set(ids.slice(0, pageSize))
    if (wanted && selected.value === wanted && ![page.selected?.id, ...ids].includes(wanted))
      selected.value = ''
  }

  return { lessons, current, reload }
}
