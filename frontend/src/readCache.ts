import { api } from './api'
import { invalidate, sameStamps, stampsOf, type Stamps, type Topic } from './readTopics'

const entryPrefix = 'phrase-gym:read:'
// Another client build may expect differently shaped data, so entries belong to one build.
const build = new URL(import.meta.url).pathname

// JSON cannot hold Infinity.
const always = Number.MAX_SAFE_INTEGER

export type ReadMark = { stamps: Stamps; until: number }
export type StoredRead<T> = { data: T; mark: ReadMark }
type Entry = ReadMark & { build: string; data: unknown }

const running = new Map<string, { mark: ReadMark; promise: Promise<StoredRead<unknown>> }>()

export function isCurrent(mark: ReadMark | null) {
  return mark !== null && Date.now() < mark.until && sameStamps(mark.stamps)
}

function readEntry(key: string): Entry | null {
  try {
    const entry = JSON.parse(localStorage.getItem(key) ?? 'null') as Entry | null
    return entry?.build === build && isCurrent(entry) ? entry : null
  } catch {
    return null
  }
}

function writeEntry(key: string, entry: Entry) {
  try {
    localStorage.setItem(key, JSON.stringify(entry))
  } catch {
    // A full store only costs later requests, and it must not stay full for the stamps.
    for (const stored of storedReads()) localStorage.removeItem(stored)
  }
}

const bounded = (until: number) => Math.min(always, until)

// Asks the server and tells under which marks the answer stays current.
export function freshRead<T>(
  path: string,
  topics: readonly Topic[],
): { mark: ReadMark; promise: Promise<StoredRead<T>> } {
  const mark = { stamps: stampsOf(topics), until: always }
  const answered = (epoch: string) => {
    if (mark.stamps.epoch !== null) mark.stamps.epoch = epoch
  }
  return {
    mark,
    promise: api<T>(path, undefined, { answered }).then((data) => ({ data, mark })),
  }
}

// Returns the stored answer while nothing changed its topics and its time bound has not passed.
export function storedRead<T>(
  path: string,
  topics: readonly Topic[],
  until: (data: T) => number = () => always,
): Promise<StoredRead<T>> {
  const key = entryPrefix + path
  const entry = readEntry(key)
  if (entry) {
    const { stamps, until } = entry
    return Promise.resolve({ data: entry.data as T, mark: { stamps, until } })
  }
  const active = running.get(path)
  if (active && sameStamps(active.mark.stamps)) return active.promise as Promise<StoredRead<T>>
  const fresh = freshRead<T>(path, topics)
  const promise = fresh.promise
    .then(({ data, mark }) => {
      const kept = { ...mark, until: bounded(until(data)) }
      writeEntry(key, { build, ...kept, data })
      return { data, mark: kept }
    })
    .finally(() => {
      if (running.get(path)?.promise === promise) running.delete(path)
    })
  running.set(path, { mark: fresh.mark, promise })
  return promise
}

// Stores data that arrived with another answer as if it had just been read.
export function keepRead<T>(
  path: string,
  topics: readonly Topic[],
  data: T,
  until: (data: T) => number,
) {
  const mark = { stamps: stampsOf(topics), until: bounded(until(data)) }
  writeEntry(entryPrefix + path, { build, ...mark, data })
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
