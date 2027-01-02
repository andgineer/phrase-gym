const storeName = 'phrase-gym:reference-audio'
// About 70 MB of sentences; beyond it the oldest downloads leave the device first.
export const keptReferences = 500

const running = new Map<string, Promise<Blob>>()

// A browser without storage still plays; it only downloads again later.
async function openStore(): Promise<Cache | null> {
  try {
    return await caches.open(storeName)
  } catch {
    return null
  }
}

async function keep(store: Cache, url: string, response: Response) {
  try {
    await store.put(url, response)
    const kept = await store.keys()
    await Promise.all(kept.slice(0, -keptReferences).map((request) => store.delete(request)))
  } catch {
    // A full device only costs a later download.
  }
}

async function load(url: string): Promise<Blob> {
  const store = await openStore()
  const kept = await store?.match(url).catch(() => undefined)
  if (kept) return kept.blob()
  // The browser's own cache would hold a second copy that deleting the phrase cannot remove.
  const response = await fetch(url, { cache: 'no-store' })
  if (!response.ok) throw new Error(`Request failed (${response.status})`)
  if (store) await keep(store, url, response.clone())
  return response.blob()
}

// A published sentence never changes its audio, and new audio always gets a new address.
export function referenceAudio(url: string): Promise<Blob> {
  const active = running.get(url)
  if (active) return active
  const promise = load(url).finally(() => running.delete(url))
  running.set(url, promise)
  return promise
}

export async function forgetReferences(urls: readonly string[]) {
  const store = await openStore()
  await Promise.all(urls.map((url) => store?.delete(url).catch(() => false)))
}
