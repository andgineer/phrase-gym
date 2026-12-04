import { api } from './api'
import { invalidate, sameStamps, stampsOf, type Stamps, type Topic } from './readTopics'

export const dayMs = 24 * 60 * 60 * 1000

const entryPrefix = 'phrase-gym:read:'
// Another client build may expect differently shaped data, so entries belong to one build.
const build = new URL(import.meta.url).pathname

type Entry = { build: string; until: number; stamps: Stamps; data: unknown }
export type ReadMark = { stamps: Stamps; until: number }

const running = new Map<string, { stamps: Stamps; promise: Promise<unknown> }>()

export function startMark(topics: readonly Topic[]): ReadMark {
  return { stamps: stampsOf(topics), until: Date.now() + dayMs }
}

export function isCurrent(mark: ReadMark | null, topics: readonly Topic[]) {
  return mark !== null && Date.now() < mark.until && sameStamps(mark.stamps, topics)
}

function readEntry(key: string): Entry | null {
  try {
    const entry = JSON.parse(localStorage.getItem(key) ?? 'null') as Entry | null
    return entry?.build === build ? entry : null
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
export function cachedRead<T>(
  path: string,
  topics: readonly Topic[],
  until: (data: T) => number = () => Infinity,
): Promise<T> {
  const key = entryPrefix + path
  const entry = readEntry(key)
  if (entry && isCurrent(entry, topics)) return Promise.resolve(entry.data as T)
  const active = running.get(path)
  if (active && sameStamps(active.stamps, topics)) return active.promise as Promise<T>
  const mark = startMark(topics)
  const promise = api<T>(path)
    .then((data) => {
      writeEntry(key, {
        build,
        stamps: mark.stamps,
        until: Math.min(mark.until, until(data)),
        data,
      })
      return data
    })
    .finally(() => {
      if (running.get(path)?.promise === promise) running.delete(path)
    })
  running.set(path, { stamps: mark.stamps, promise })
  return promise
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

export function pruneOtherBuilds() {
  for (const key of storedReads()) if (!readEntry(key)) localStorage.removeItem(key)
}
