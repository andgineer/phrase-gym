import { beforeEach, expect, it, vi } from 'vitest'
import { languagePath, loadLanguageLine, useLanguageLine } from '../src/composables/useLanguageLine'
import { languageLine, languageName, shownLanguages, type LanguageLine } from '../src/languages'

const line = (shown: LanguageLine['shown'], germanPhrases = 0): LanguageLine => ({
  shown,
  languages: [
    { language: 'en', name: 'English', phrase_count: 3, waiting_requests: 0 },
    { language: 'de', name: 'German', phrase_count: germanPhrases, waiting_requests: 0 },
  ],
  catalog: [
    { language: 'en', name: 'English' },
    { language: 'de', name: 'German' },
    { language: 'sr', name: 'Serbian' },
  ],
})
const requests: string[] = []
let answers: Response[] = []

beforeEach(() => {
  requests.length = 0
  answers = []
  languageLine.value = null
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string, init?: RequestInit) => {
      requests.push(`${init?.method ?? 'GET'} ${url}`)
      return answers.shift() ?? new Response('{}', { status: 500 })
    }),
  )
})

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })

it('names each action’s address', () => {
  expect(languagePath('de', 'show')).toBe('/languages/de/show')
  expect(languagePath('de', 'hide')).toBe('/languages/de/hide')
  expect(languagePath('de', 'delete')).toBe('/languages/de')
})

it('shows the server’s line and names its languages', async () => {
  answers = [json(line(['de', 'en']))]
  await loadLanguageLine()
  expect(shownLanguages.value).toEqual(['de', 'en'])
  expect(languageName('de')).toBe('German')
  // A language that is not listed is still named from the catalog.
  expect(languageName('sr')).toBe('Serbian')
  expect(languageName('xx')).toBe('xx')
})

it('takes the line each change returns', async () => {
  const { change, error } = useLanguageLine()
  answers = [json(line(['en']))]
  expect(await change('de', 'hide')).toBe(true)
  expect(shownLanguages.value).toEqual(['en'])
  expect(error.value).toBe('')
  expect(requests).toEqual(['POST /api/languages/de/hide'])
})

it('keeps a language hidden when the opening Settings request finishes last', async () => {
  const { refresh, change } = useLanguageLine()
  const original = line(['en', 'de'], 2)
  languageLine.value = original
  let finishRefresh!: (response: Response) => void
  vi.mocked(fetch).mockReturnValueOnce(new Promise((resolve) => (finishRefresh = resolve)))
  const opening = refresh()

  answers = [json(line(['en'], 2))]
  expect(await change('de', 'hide')).toBe(true)
  finishRefresh(json(original))
  await opening
  expect(shownLanguages.value).toEqual(['en'])
})

it('reports a refusal and rereads the counts that caused it', async () => {
  languageLine.value = line(['en', 'de'])
  const { change, error, busy } = useLanguageLine()
  const detail = 'German has 2 phrases. Hide it to keep them, or delete its phrases first.'
  answers = [json({ detail }, 409), json(line(['en', 'de'], 2))]
  expect(await change('de', 'delete')).toBe(false)
  expect(error.value).toBe(detail)
  expect(busy.value).toBe(false)
  expect(languageLine.value?.languages[1]?.phrase_count).toBe(2)
  expect(requests).toEqual(['DELETE /api/languages/de', 'GET /api/languages'])
})
