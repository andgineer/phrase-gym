import { beforeEach, expect, test, vi } from 'vitest'
import { api } from '../src/api'
import { usePagedList } from '../src/composables/usePagedList'
import { invalidate } from '../src/readTopics'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()),
  api: vi.fn(),
}))

const total = 120
let version = 'old'
function serve(path: string) {
  const query = new URLSearchParams(path.split('?')[1])
  const offset = Number(query.get('offset'))
  const limit = Number(query.get('limit'))
  const end = Math.min(offset + limit, total)
  const items = Array.from({ length: end - offset }, (_, index) => `${version}-${offset + index}`)
  return { items, next_offset: end < total ? end : null }
}

beforeEach(() => {
  version = 'old'
  vi.mocked(api).mockReset()
  vi.mocked(api).mockImplementation(async (path) => serve(path))
})

const requested = () => vi.mocked(api).mock.calls.map(([path]) => path)

test('refresh reloads every loaded item in pages the server accepts', async () => {
  const list = usePagedList<string>(() => '/lessons?query=')
  await list.reload()
  for (let page = 1; page < 6; page++) await list.more()
  expect(list.items.value).toHaveLength(120)
  expect(list.nextOffset.value).toBeNull()
  vi.mocked(api).mockClear()
  version = 'new'
  await list.refresh()
  expect(requested()).toEqual([
    '/lessons?query=&offset=0&limit=100',
    '/lessons?query=&offset=100&limit=20',
  ])
  expect(list.items.value).toHaveLength(120)
  expect(list.items.value.at(-1)).toBe('new-119')
  expect(list.nextOffset.value).toBeNull()
})

test('a slower earlier refresh cannot replace a newer reload', async () => {
  const list = usePagedList<string>(() => '/lessons?query=')
  await list.reload()
  let release!: () => void
  const held = new Promise<void>((resolve) => (release = resolve))
  vi.mocked(api).mockImplementationOnce(async (path) => {
    await held
    return serve(path)
  })
  const slow = list.refresh()
  version = 'newer'
  await list.reload()
  release()
  await slow
  expect(list.items.value[0]).toBe('newer-0')
  expect(list.items.value).toHaveLength(20)
})

test('pagination waits for an authoritative first page after its old offset is invalidated', async () => {
  const list = usePagedList<string>(() => '/lessons')
  await list.reload()
  let release!: () => void
  const held = new Promise<void>((resolve) => (release = resolve))
  vi.mocked(api).mockClear()
  vi.mocked(api).mockImplementationOnce(async (path) => {
    await held
    return serve(path)
  })
  version = 'new'
  const replacement = list.refresh()
  expect(list.canLoadMore.value).toBe(false)
  await list.more()
  expect(requested()).toEqual(['/lessons?offset=0&limit=20'])
  release()
  await replacement
  await list.more()
  expect(list.items.value).toHaveLength(40)
  expect(list.items.value[20]).toBe('new-20')
})

type PendingPage = { items: string[]; next_offset: number | null; pending: boolean }
const keptList = (pending = () => false, searching = false) => {
  vi.mocked(api).mockImplementation(async (path) => ({ ...serve(path), pending: pending() }))
  return usePagedList<string, PendingPage>(() => '/phrases', undefined, undefined, {
    when: () => !searching,
    until: (page) => (page.pending ? 0 : Infinity),
  })
}

test('a reopened list reuses its kept pages until a write changes them', async () => {
  const first = keptList()
  await first.reload()
  await first.more()
  const reopened = keptList()
  await reopened.reload()
  await reopened.more()
  expect(reopened.items.value).toHaveLength(40)
  expect(reopened.current()).toBe(true)
  expect(requested()).toHaveLength(2)
  invalidate(['lessons'])
  expect(reopened.current()).toBe(false)
  await keptList().reload()
  expect(requested()).toHaveLength(3)
})

test('a list read while Coach is preparing is read again', async () => {
  let pending = true
  const first = keptList(() => pending)
  await first.reload()
  expect(first.current()).toBe(false)
  pending = false
  await keptList().reload()
  await keptList().reload()
  expect(requested()).toHaveLength(2)
})

test('search results are not kept', async () => {
  await keptList(undefined, true).reload()
  await keptList(undefined, true).reload()
  expect(requested()).toHaveLength(2)
  expect(localStorage.length).toBe(0)
})
