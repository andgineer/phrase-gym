import { onMounted, onUnmounted } from 'vue'
import { forgetReads } from '../readCache'

const refreshers = new Set<() => unknown>()

function returned() {
  if (document.visibilityState === 'visible') for (const refresh of refreshers) refresh()
}

function listen(add: boolean) {
  const method = add ? 'addEventListener' : 'removeEventListener'
  document[method]('visibilitychange', returned)
  window[method]('focus', returned)
  window[method]('pageshow', returned)
}

// Reads check their cache on return: a sleeping page can wake on a new learning day.
export function usePageReturn(refresh: () => unknown) {
  onMounted(() => {
    if (!refreshers.size) listen(true)
    refreshers.add(refresh)
  })
  onUnmounted(() => {
    refreshers.delete(refresh)
    if (!refreshers.size) listen(false)
  })
}

// Sync drops every stored read, so each open view asks the server again.
export async function syncReads() {
  forgetReads()
  await Promise.allSettled([...refreshers].map((refresh) => refresh()))
}
