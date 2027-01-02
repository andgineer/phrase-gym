import { api } from './api'
import { invalidate, sameStamps, stampsOf, type Stamps, type Topic } from './readTopics'

export const dayMs = 24 * 60 * 60 * 1000

const entryPrefix = 'phrase-gym:read:'
// Another client build may expect differently shaped data, so entries belong to one build.
const build = new URL(import.meta.url).pathname

export type ReadMark = { stamps: Stamps; until: number }
export type StoredRead<T> = { data: T; mark: ReadMark }
type Entry = ReadMark & { build: string; data: unknown }

const running = new Map<string, { stamps: Stamps; promise: Promise<StoredRead<unknown>> }>()

export function startMark(topics: readonly Topic[]): ReadMark {
  return { stamps: stampsOf(topics), until: Date.now() + dayMs }
}

export function isCurrent(mark: ReadMark | null, topics: readonly Topic[]) {
  return mark !== null && Date.now() < mark.until && sameStamps(mark.stamps, topics)
}

function readEntry(key: string): Entry | null {
  try {
    const entry = JSON.parse(localStorage.getItem(key) ?? 'null') as Entry | null
    return entry?.build === build && Date.now() < entry.until ? entry : null
  } catch {
    return null
  }
}

function writeEntry(key: string, entry: Entry) {
  try {
    localStorage.setItem(key, JSON.stringify(entry))
  } catch {
    // A full store only costs a later request.
  }
}

// Returns the stored answer while no write touched its topics, its time bound and a day have not passed.
export function storedRead<T>(
  path: string,
  topics: readonly Topic[],
  until: (data: T) => number = () => Infinity,
): Promise<StoredRead<T>> {
  const key = entryPrefix + path
  const entry = readEntry(key)
  if (entry && isCurrent(entry, topics)) {
    const { stamps, until } = entry
    return Promise.resolve({ data: entry.data as T, mark: { stamps, until } })
  }
  const active = running.get(path)
  if (active && sameStamps(active.stamps, topics)) return active.promise as Promise<StoredRead<T>>
  const started = startMark(topics)
  const promise = api<T>(path)
    .then((data) => {
      const mark = { ...started, until: Math.min(started.until, until(data)) }
      writeEntry(key, { build, ...mark, data })
      return { data, mark }
    })
    .finally(() => {
      if (running.get(path)?.promise === promise) running.delete(path)
    })
  running.set(path, { stamps: started.stamps, promise })
  return promise
}

export async function cachedRead<T>(
  path: string,
  topics: readonly Topic[],
  until?: (data: T) => number,
): Promise<T> {
  return (await storedRead(path, topics, until)).data
}

function storedReads() {
  return Array.from({ length: localStorage.length }, (_, index) => localStorage.key(index)).filter(
    (key): key is string => key?.startsWith(entryPrefix) ?? false,
  )
}

export function forgetReads() {
  for (const key of storedReads()) localStorage.removeItem(key)
  invalidate()
}

export function pruneReads() {
  for (const key of storedReads()) if (!readEntry(key)) localStorage.removeItem(key)
}
