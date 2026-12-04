import { computed, ref, shallowRef } from 'vue'
import { api } from '../api'
import { isCurrent, startMark, type ReadMark } from '../readCache'
import type { Topic } from '../readTopics'

type Page<T> = { items: T[]; next_offset: number | null }
// The server's page limit.
const largestPage = 100

export function usePagedList<T, P extends Page<T> = Page<T>>(
  path: () => string,
  pageSize = 20,
  topics: readonly Topic[] = ['practice', 'lessons', 'coach'],
) {
  const items = shallowRef<T[]>([])
  const page = shallowRef<P | null>(null)
  const nextOffset = ref<number | null>(null)
  const loading = ref(false)
  const loaded = ref(false)
  const error = ref('')
  const baseReady = ref(false)
  const canLoadMore = computed(() => baseReady.value && !loading.value && nextOffset.value !== null)
  let sequence = 0
  let mark: ReadMark | null = null

  async function fetchItems(offset: number, wanted: number) {
    const request = ++sequence
    const started = startMark(topics)
    const base = path()
    const separator = base.includes('?') ? '&' : '?'
    if (!offset) baseReady.value = false
    loading.value = true
    error.value = ''
    try {
      let fetched: T[] = []
      let next: P
      let start = offset
      do {
        const limit = Math.min(wanted - fetched.length, largestPage)
        next = await api<P>(`${base}${separator}offset=${start}&limit=${limit}`)
        // A slower response for an earlier query must not replace newer results.
        if (request !== sequence) return
        fetched = [...fetched, ...next.items]
        start = next.next_offset ?? start
      } while (fetched.length < wanted && next.next_offset !== null)
      items.value = offset ? [...items.value, ...fetched] : fetched
      page.value = next
      nextOffset.value = next.next_offset
      if (!offset) mark = started
      loaded.value = true
      baseReady.value = true
      return next
    } catch (cause) {
      if (request === sequence) error.value = String(cause)
    } finally {
      if (request === sequence) loading.value = false
    }
  }

  return {
    items,
    page,
    nextOffset,
    loading,
    canLoadMore,
    loaded,
    error,
    // Whether the first page still reflects every write since it was read, within a day.
    current: () => loaded.value && isCurrent(mark, topics),
    reload: () => fetchItems(0, pageSize),
    // Reloads every item already shown, so a chosen later item keeps fresh data.
    refresh: () => fetchItems(0, Math.max(items.value.length, pageSize)),
    async more() {
      const offset = nextOffset.value
      if (canLoadMore.value && offset !== null) await fetchItems(offset, pageSize)
    },
  }
}
