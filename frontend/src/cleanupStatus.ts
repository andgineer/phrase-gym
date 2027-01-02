import { ref } from 'vue'
import { api } from './api'
import type { CleanupStatus } from './libraryTypes'

const unfinishedKey = 'phrase-gym:cleanup-unfinished'
const status = ref<CleanupStatus>({ pending: 0, error: null })
const failure = ref('')

function set(next: CleanupStatus) {
  status.value = next
  if (next.pending) localStorage.setItem(unfinishedKey, '1')
  else localStorage.removeItem(unfinishedKey)
}

async function update(request: Promise<CleanupStatus>) {
  try {
    set(await request)
    failure.value = ''
  } catch (cause) {
    failure.value = String(cause)
  }
}

const refresh = () => update(api<CleanupStatus>('/cleanup'))

export const fileCleanup = {
  status,
  failure,
  refresh,
  // Only a deletion made here whose files were left behind is worth asking about after a restart.
  resume: async () => {
    if (localStorage.getItem(unfinishedKey)) await refresh()
  },
  retry: () => update(api<CleanupStatus>('/cleanup/retry', { method: 'POST' })),
  set,
}
