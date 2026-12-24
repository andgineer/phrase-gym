import { watch } from 'vue'
import { takeTransfers } from '../takeTransfers'
import type { Recording, RecordingPage } from '../studyTypes'
import { usePagedList } from './usePagedList'

export function useSavedRecordings(sentenceId: () => string) {
  const takes = usePagedList<Recording, RecordingPage>(
    () => `/sentences/${encodeURIComponent(sentenceId())}/recordings`,
    10,
  )
  watch(takeTransfers.savedRevision, () => void takes.refresh())
  watch(sentenceId, () => void takes.reload(), { immediate: true })
  return takes
}
