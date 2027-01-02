import { beforeEach, expect, test, vi } from 'vitest'
import { forgetReferences, keptReferences, referenceAudio } from '../src/referenceAudio'

const kept = new Map<string, Response>()
const fetched: string[] = []
let full = false

const store = {
  match: async (url: string) => kept.get(url)?.clone(),
  put: async (url: string, response: Response) => {
    if (full) throw new DOMException('Full', 'QuotaExceededError')
    kept.set(url, response)
  },
  keys: async () => [...kept.keys()],
  delete: async (url: string) => kept.delete(url),
}

beforeEach(() => {
  kept.clear()
  fetched.length = 0
  full = false
  vi.stubGlobal('caches', { open: async () => store })
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string) => {
      fetched.push(url)
      return new Response(`audio of ${url}`)
    }),
  )
})

const text = async (url: string) => (await referenceAudio(url)).text()

test('a sentence is downloaded once and then played from the device', async () => {
  expect(await text('/one')).toBe('audio of /one')
  expect(await text('/one')).toBe('audio of /one')
  expect(fetched).toEqual(['/one'])
})

test('simultaneous plays share one download', async () => {
  expect(await Promise.all([text('/one'), text('/one')])).toEqual([
    'audio of /one',
    'audio of /one',
  ])
  expect(fetched).toEqual(['/one'])
})

test('a refused download is not kept and the next press asks again', async () => {
  vi.mocked(fetch).mockResolvedValueOnce(new Response('{}', { status: 503 }))
  await expect(referenceAudio('/one')).rejects.toThrow('503')
  expect(kept.size).toBe(0)
  expect(await text('/one')).toBe('audio of /one')
})

test.each(['full', 'missing'])('a %s device store still plays', async (problem) => {
  if (problem === 'full') full = true
  else vi.stubGlobal('caches', undefined)
  expect(await text('/one')).toBe('audio of /one')
  expect(await text('/one')).toBe('audio of /one')
  expect(fetched).toEqual(['/one', '/one'])
})

test('the oldest downloads leave once the limit is reached', async () => {
  for (let index = 0; index < keptReferences; index++) kept.set(`/old-${index}`, new Response())
  await referenceAudio('/new')
  expect(kept.size).toBe(keptReferences)
  expect(kept.has('/old-0')).toBe(false)
  expect(kept.has('/new')).toBe(true)
})

test('deleted sentences leave the device', async () => {
  await referenceAudio('/one')
  await referenceAudio('/two')
  await forgetReferences(['/one', '/never-heard'])
  expect([...kept.keys()]).toEqual(['/two'])
})
