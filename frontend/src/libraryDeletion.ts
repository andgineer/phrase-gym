import { onMounted, onUnmounted, ref, watch } from 'vue'

const key = 'phrase-gym:library-deletion'
const revision = ref(0)

export function announceDeletion() {
  revision.value++
  localStorage.setItem(key, crypto.randomUUID())
}

export function useDeletionRefresh(refresh: () => void) {
  const changed = (event: StorageEvent) => {
    if (event.key === key) refresh()
  }
  watch(revision, refresh)
  onMounted(() => window.addEventListener('storage', changed))
  onUnmounted(() => window.removeEventListener('storage', changed))
}
