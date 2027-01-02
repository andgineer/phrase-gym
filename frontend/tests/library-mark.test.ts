import { beforeEach, expect, test, vi } from 'vitest'
import { api } from '../src/api'
import type { components } from '../src/api.generated'
import { appVersion, knownLibrary } from '../src/libraryMark'
import { keepCounts, readFacts, readToday } from '../src/practiceReads'
import { cachedRead } from '../src/readCache'
import { facts } from './facts-fixture'

type Answer = { mark: string; elsewhere?: boolean; version?: string; body?: unknown }
type Sent = { path: string; mark: string; browser: string; answer: (answer: Answer) => void }

// Requests wait here until the test answers them, in any order.
const sent: Sent[] = []
const later = Date.now() + 60_000
const today = (due_count: number, changes: object = {}) =>
  ({
    due_count,
    fresh_until: new Date(later).toISOString(),
    coach_pending: 0,
    ...changes,
  }) as components['schemas']['PracticeToday']
const counts = (due: number, changes: object = {}) => ({
  language: 'en',
  lesson_id: null,
  today: today(due, changes),
  facts: facts({ fresh_until: new Date(later).toISOString() }),
})

beforeEach(() => {
  sent.length = 0
  vi.stubGlobal(
    'fetch',
    vi.fn(
      (url: string, init: RequestInit) =>
        new Promise((resolve) => {
          const headers = new Headers(init.headers)
          sent.push({
            path: url.replace('/api', ''),
            mark: headers.get('phrase-gym-library')!,
            browser: headers.get('phrase-gym-browser')!,
            answer: ({ mark, elsewhere, version = '1', body = {} }) =>
              resolve(
                new Response(JSON.stringify(body), {
                  headers: {
                    'phrase-gym-library': mark,
                    'phrase-gym-version': version,
                    ...(elsewhere ? { 'phrase-gym-changed-elsewhere': '1' } : {}),
                  },
                }),
              ),
          })
        }),
    ),
  )
})

const list = () => cachedRead<unknown>('/phrases?language=en', ['lessons', 'coach'])
const fixed = () => cachedRead<unknown>('/settings/return-paces', [])
const settings = () => cachedRead<unknown>('/settings', ['settings'])
const write = (path: string, keep?: (answer: unknown) => void) =>
  api<unknown>(path, { method: 'POST', body: '{}' }, { keep })

async function answered(read: Promise<unknown>, answer: Answer) {
  sent.at(-1)!.answer(answer)
  return read
}
async function asks(read: () => Promise<unknown>, answer: Answer = { mark: 'x' }) {
  const before = sent.length
  const reading = read()
  const asked = sent.length > before
  if (asked) sent.at(-1)!.answer(answer)
  await reading
  return asked
}

test('each request names this browser and the last mark it heard', async () => {
  await answered(list(), { mark: 'a', elsewhere: true })
  await answered(write('/practice/daily'), { mark: 'b' })
  await answered(write('/practice/daily'), { mark: 'c' })
  expect(sent.map(({ mark }) => mark)).toEqual(['', 'a', 'b'])
  expect(new Set(sent.map(({ browser }) => browser)).size).toBe(1)
  expect(sent[0]!.browser).toMatch(/.{36}/)
})

test('a change made elsewhere outdates every list, which asks again only when opened', async () => {
  await answered(list(), { mark: 'a', elsewhere: true })
  await answered(fixed(), { mark: 'a' })
  expect(await asks(list)).toBe(false)
  await answered(write('/practice/daily'), { mark: 'c', elsewhere: true })
  expect(sent).toHaveLength(3)
  expect(await asks(list, { mark: 'c' })).toBe(true)
  expect(await asks(list)).toBe(false)
  expect(await asks(fixed)).toBe(false)
})

test('reads that overlap the first news of a change are all kept', async () => {
  await answered(list(), { mark: 'a', elsewhere: true })
  const reads = [settings(), cachedRead('/languages', ['settings'])]
  sent[1]!.answer({ mark: 'b', elsewhere: true })
  sent[2]!.answer({ mark: 'b', elsewhere: true })
  await Promise.all(reads)
  expect(await asks(settings)).toBe(false)
  expect(await asks(() => cachedRead('/languages', ['settings']))).toBe(false)
  expect(await asks(list)).toBe(true)
})

test('overlapping own writes keep the lists, in whichever order their answers arrive', async () => {
  for (const order of [
    [0, 1],
    [1, 0],
  ]) {
    localStorage.clear()
    sent.length = 0
    await answered(list(), { mark: 'a', elsewhere: true })
    const writes = [write('/recordings'), write('/practice/complete')]
    const marks = ['b', 'c']
    for (const index of order) {
      sent[1 + index!]!.answer({ mark: marks[index!]! })
      await writes[index!]
    }
    expect(await asks(list)).toBe(false)
    expect(['b', 'c']).toContain(knownLibrary().mark)
  }
})

test('an own write does not hide a change made elsewhere at the same moment', async () => {
  await answered(list(), { mark: 'a', elsewhere: true })
  const writes = [write('/recordings'), write('/practice/complete')]
  sent[2]!.answer({ mark: 'd', elsewhere: true })
  await writes[1]
  sent[1]!.answer({ mark: 'b' })
  await writes[0]
  expect(await asks(list, { mark: 'd' })).toBe(true)
})

test('a list read before a change elsewhere but answered after its news asks again', async () => {
  await answered(settings(), { mark: 'a', elsewhere: true })
  const reading = list()
  const writing = write('/practice/daily')
  sent[2]!.answer({ mark: 'c', elsewhere: true })
  await writing
  sent[1]!.answer({ mark: 'a' })
  await reading
  expect(await asks(list)).toBe(true)
})

test('another application version outdates the lists and is shown', async () => {
  await answered(list(), { mark: 'a', elsewhere: true, version: '1' })
  await answered(write('/practice/daily'), { mark: 'b', version: '2' })
  expect(appVersion.value).toBe('2')
  expect(await asks(list, { mark: 'b', version: '2' })).toBe(true)
  expect(await asks(list)).toBe(false)
})

test('an answer without marks changes nothing', async () => {
  await answered(list(), { mark: 'a', elsewhere: true })
  vi.mocked(fetch).mockResolvedValueOnce(new Response('{}', { status: 502 }))
  await expect(write('/practice/daily')).rejects.toThrow('502')
  expect(await asks(list)).toBe(false)
})

const grade = (due: number, changes?: object) =>
  write('/practice/complete', () => keepCounts(counts(due, changes)))

test('a grade answers with the counts, so the entry asks for nothing', async () => {
  await answered(readToday('en', ''), { mark: 'a', elsewhere: true, body: today(5) })
  await answered(grade(4), { mark: 'b' })
  expect((await readToday('en', '')).due_count).toBe(4)
  expect((await readFacts('en')).work.practice_days).toBe(3)
  expect(sent).toHaveLength(2)
  // Another lesson's counts did not arrive with the grade.
  expect(await asks(() => readToday('en', 'lesson'), { mark: 'b', body: today(1) })).toBe(true)
})

test.each([
  ['a change elsewhere', { mark: 'c', elsewhere: true }, {}],
  ['unfinished Coach work', { mark: 'b' }, { coach_pending: 1 }],
])('counts that came with %s are asked for again', async (_, answer, changes) => {
  await answered(list(), { mark: 'a', elsewhere: true })
  await answered(grade(4, changes), answer)
  expect(await asks(() => readToday('en', ''), { mark: 'c', body: today(4) })).toBe(true)
})

test('counts are asked for again when a take was saved during the grade', async () => {
  await answered(list(), { mark: 'a', elsewhere: true })
  const saving = write('/recordings')
  const grading = grade(4)
  sent[1]!.answer({ mark: 'b' })
  await saving
  sent[2]!.answer({ mark: 'c' })
  await grading
  expect(await asks(() => readFacts('en'), { mark: 'c', body: facts() })).toBe(true)
})

test('a full store gives up its reads instead of blocking writes', async () => {
  await answered(list(), { mark: 'a', elsewhere: true })
  const store = localStorage.setItem
  localStorage.setItem = (key, value) => {
    if (key.startsWith('phrase-gym:read:')) throw new Error('QuotaExceededError')
    store(key, value)
  }
  await answered(settings(), { mark: 'a' })
  localStorage.setItem = store
  expect(await asks(list)).toBe(true)
  expect(await asks(settings)).toBe(true)
})
