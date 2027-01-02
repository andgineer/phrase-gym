import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { api } from '../src/api'
import { cachedRead, forgetReads, pruneReads } from '../src/readCache'
import { everyTopic, invalidate, topicsWrittenBy } from '../src/readTopics'

let answer = 0
const fetched: string[] = []

beforeEach(() => {
  answer = 0
  fetched.length = 0
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string, init?: RequestInit) => {
      fetched.push(`${init?.method ?? 'GET'} ${url}`)
      return new Response(JSON.stringify({ answer: ++answer }), { status: 200 })
    }),
  )
})
afterEach(() => vi.useRealTimers())

const read = (until?: (data: { answer: number }) => number) =>
  cachedRead<{ answer: number }>('/practice/today?language=en', ['practice'], until)

test('a stored read is reused without a request until a write changes its topic', async () => {
  expect((await read()).answer).toBe(1)
  expect((await read()).answer).toBe(1)
  await api('/coach/requests', { method: 'POST', body: '{}' })
  expect((await read()).answer).toBe(1)
  await api('/practice/daily', { method: 'POST', body: '{}' })
  expect((await read()).answer).toBe(4)
  expect(fetched).toEqual([
    'GET /api/practice/today?language=en',
    'POST /api/coach/requests',
    'POST /api/practice/daily',
    'GET /api/practice/today?language=en',
  ])
})

test('a read expires only at its own time bound', async () => {
  vi.useFakeTimers({ now: 0, toFake: ['Date'] })
  expect((await read((data) => (data.answer === 1 ? 1000 : Infinity))).answer).toBe(1)
  vi.setSystemTime(999)
  expect((await read()).answer).toBe(1)
  vi.setSystemTime(1000)
  expect((await read()).answer).toBe(2)
  vi.setSystemTime(1000 + 400 * 24 * 60 * 60 * 1000)
  expect((await read()).answer).toBe(2)
})

test('simultaneous reads share one request, and a mark during it keeps the answer stale', async () => {
  const pending = read()
  const shared = read()
  invalidate(['practice'])
  expect([(await pending).answer, (await shared).answer]).toEqual([1, 1])
  expect((await read()).answer).toBe(2)
  expect(fetched).toHaveLength(2)
})

test('Sync forgets every stored read', async () => {
  await read()
  await cachedRead('/health', [])
  forgetReads()
  await read()
  await cachedRead('/health', [])
  expect(fetched).toHaveLength(4)
})

test('opening the app drops reads that can no longer be reused', async () => {
  vi.useFakeTimers({ now: 0, toFake: ['Date'] })
  await read(() => 1000)
  await cachedRead('/health', [])
  const before = localStorage.length
  vi.setSystemTime(1000)
  pruneReads()
  expect(localStorage.length).toBe(before - 1)
  await cachedRead('/health', [])
  expect(fetched).toHaveLength(2)
})

test('writes name the data they can change', () => {
  expect(topicsWrittenBy('/practice/daily')).toEqual(['practice'])
  expect(topicsWrittenBy('/practice/reveal')).toEqual([])
  expect(topicsWrittenBy('/practice/complete')).toEqual(['practice', 'facts'])
  expect(topicsWrittenBy('/recordings')).toEqual(['facts'])
  expect(topicsWrittenBy('/imports/coach-1/notice')).toEqual(['facts'])
  expect(topicsWrittenBy('/settings')).toEqual(['settings'])
  expect(topicsWrittenBy('/coach/requests/coach-1/retry')).toEqual(['coach', 'lessons'])
  expect(topicsWrittenBy('/phrases/one')).toEqual(everyTopic)
})
