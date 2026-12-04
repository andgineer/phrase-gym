import { onMounted, onUnmounted, ref, watch } from 'vue'
import { invalidate } from './readTopics'

const key = 'phrase-gym:library-deletion'
const revision = ref(0)

export function announceDeletion() {
  revision.value++
  localStorage.setItem(key, crypto.randomUUID())
}

export function useDeletionRefresh(refresh: () => void) {
  const changed = (event: StorageEvent) => {
    if (event.key !== key) return
    // The deleting tab already marked its write; a missed or replayed notice must not reuse reads.
    invalidate()
    refresh()
  }
  watch(revision, refresh)
  onMounted(() => window.addEventListener('storage', changed))
  onUnmounted(() => window.removeEventListener('storage', changed))
}
