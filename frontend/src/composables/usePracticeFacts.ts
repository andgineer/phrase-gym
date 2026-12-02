import { onMounted, ref, shallowRef, watch } from 'vue'
import { api } from '../api'
import { useDeletionRefresh } from '../libraryDeletion'
import { takeTransfers } from '../takeTransfers'
import type { PracticeFacts, StudiedPage, StudiedPhrase } from '../factsTypes'
import { observeLearningDay } from '../learningDay'
import type { LearningLanguage } from '../languages'
import { usePageReturn } from './usePageReturn'
import { usePagedList } from './usePagedList'

// Today and Total describe this language; Progress and the streak count every language.
export function usePracticeFacts(language: LearningLanguage) {
  const facts = shallowRef<PracticeFacts | null>(null)
  const error = ref('')
  const listing = ref(false)
  const studied = usePagedList<StudiedPhrase, StudiedPage>(
    () =>
      `/practice/studied?language=${language}&learning_date=${facts.value?.learning_date ?? ''}`,
    5,
  )
  let sequence = 0

  // Counts are cheap to refresh; the paged list restarts only when asked or on a new day.
  async function reload(list = false) {
    const request = ++sequence
    try {
      const next = await api<PracticeFacts>(`/practice/facts?language=${language}`)
      if (request !== sequence) return
      const newDay = facts.value !== null && facts.value.learning_date !== next.learning_date
      observeLearningDay(next.learning_date)
      facts.value = next
      error.value = ''
      if (listing.value && newDay) await studied.reload()
      else if (listing.value && list) await studied.refresh()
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
  usePageReturn(() => void reload(true))
  useDeletionRefresh(() => void reload(true))
  onMounted(() => void reload())

  return {
    facts,
    error,
    listing,
    studied,
    pendingUploads: takeTransfers.pendingUploads,
    refresh: () => reload(true),
    toggleList,
    dismiss,
  }
}
