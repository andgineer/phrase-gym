import { computed, onMounted, ref, shallowRef, watch } from 'vue'
import { api } from '../api'
import { cachedRead } from '../readCache'
import { useDeletionRefresh } from '../libraryDeletion'
import { takeTransfers } from '../takeTransfers'
import type { PracticeFacts, StudiedPage, StudiedPhrase } from '../factsTypes'
import { observeLearningDay } from '../learningDay'
import type { LearningLanguage } from '../languages'
import { usePageReturn } from './usePageReturn'
import { usePagedList } from './usePagedList'

const studiedTopics = ['practice', 'lessons', 'coach', 'settings'] as const

// Today and Total describe this language; Progress and the streak count every language.
export function usePracticeFacts(language: LearningLanguage) {
  const facts = shallowRef<PracticeFacts | null>(null)
  const error = ref('')
  const listing = ref(false)
  const studied = usePagedList<StudiedPhrase, StudiedPage>(
    () =>
      `/practice/studied?language=${language}&learning_date=${facts.value?.learning_date ?? ''}`,
    5,
    studiedTopics,
  )
  const rebasePending = ref(false)
  const canLoadMore = computed(() => !rebasePending.value && studied.canLoadMore.value)
  let sequence = 0
  let studiedDay: string | undefined

  // A background counts refresh can supersede the request that queued a list refresh.
  async function reload(list = false) {
    if (list && listing.value && !studied.current()) rebasePending.value = true
    const request = ++sequence
    try {
      const next = await cachedRead<PracticeFacts>(
        `/practice/facts?language=${language}`,
        studiedTopics,
        (read) => Date.parse(read.fresh_until),
      )
      if (request !== sequence) return
      observeLearningDay(next.learning_date)
      facts.value = next
      error.value = ''
      const newDay = studiedDay !== next.learning_date
      if (!listing.value || !(newDay || rebasePending.value)) return
      rebasePending.value = true
      const page = await (newDay ? studied.reload() : studied.refresh())
      if (request === sequence && page) {
        studiedDay = next.learning_date
        rebasePending.value = false
      }
    } catch (cause) {
      if (request === sequence) error.value = String(cause)
    }
  }

  async function dismiss(packageId: string) {
    try {
      await api<null>(`/imports/${encodeURIComponent(packageId)}/notice`, { method: 'DELETE' })
      const current = facts.value
      if (current)
        facts.value = {
          ...current,
          notices: current.notices.filter((notice) => notice.package_id !== packageId),
        }
    } catch (cause) {
      error.value = String(cause)
    }
  }

  async function toggleList() {
    listing.value = !listing.value
    // Fresh facts fix the learning date before the list is fetched for it.
    if (listing.value) await reload(true)
  }

  // A finished background upload turns a pending take into an available recording.
  watch(takeTransfers.savedRevision, () => void reload())
  usePageReturn(() => reload(true))
  useDeletionRefresh(() => void reload(true))
  onMounted(() => void reload())

  return {
    facts,
    error,
    listing,
    studied,
    canLoadMore,
    async moreStudied() {
      if (canLoadMore.value) await studied.more()
    },
    pendingUploads: takeTransfers.pendingUploads,
    refresh: () => reload(true),
    toggleList,
    dismiss,
  }
}
