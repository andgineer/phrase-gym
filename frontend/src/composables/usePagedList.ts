import { computed, ref, shallowRef } from 'vue'
import { api } from '../api'
import { isCurrent, startMark, storedRead, type ReadMark } from '../readCache'
import type { Topic } from '../readTopics'

type Page<T> = { items: T[]; next_offset: number | null }
// Which pages stay on the device, and until when one of them can be reused.
type Keeping<P> = { when: () => boolean; until?: (page: P) => number }
// The server's page limit.
const largestPage = 100

export function usePagedList<T, P extends Page<T> = Page<T>>(
  path: () => string,
  pageSize = 20,
  topics: readonly Topic[] = ['practice', 'lessons', 'coach'],
  keeping?: Keeping<P>,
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

  async function read(path: string) {
    if (keeping?.when()) return storedRead<P>(path, topics, keeping.until)
    const started = startMark(topics)
    return { data: await api<P>(path), mark: started }
  }

  async function fetchItems(offset: number, wanted: number) {
    const request = ++sequence
    const base = path()
    const separator = base.includes('?') ? '&' : '?'
    if (!offset) baseReady.value = false
    loading.value = true
    error.value = ''
    try {
      let fetched: T[] = []
      let first: ReadMark | null = null
      let next: P
      let start = offset
      do {
        const limit = Math.min(wanted - fetched.length, largestPage)
        const answer = await read(`${base}${separator}offset=${start}&limit=${limit}`)
        // A slower response for an earlier query must not replace newer results.
        if (request !== sequence) return
        next = answer.data
        first ??= answer.mark
        fetched = [...fetched, ...next.items]
        start = next.next_offset ?? start
      } while (fetched.length < wanted && next.next_offset !== null)
      items.value = offset ? [...items.value, ...fetched] : fetched
      page.value = next
      nextOffset.value = next.next_offset
      if (!offset) mark = first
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
    // Whether the first page still reflects every write since it was read, within its time bound.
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
