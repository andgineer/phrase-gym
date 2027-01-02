import type { Page } from '@playwright/test'
import { expect } from './fixtures'

export async function importStatus(page: Page, packageId: string) {
  return (await page.request.get(`/api/imports/${packageId}`)).json()
}

export const freshRequestId = () => `coach-${crypto.randomUUID()}`

// A finished Coach request is gone; its rejection notice or its absence tells how it ended.
export async function coachOutcome(page: Page, requestId: string): Promise<string> {
  const response = await page.request.get(`/api/imports/${requestId}`)
  if (response.ok()) return (await response.json()).status
  const inbox = await (await page.request.get('/api/coach/inbox')).json()
  const item = inbox.items.find((entry: { request_id: string }) => entry.request_id === requestId)
  return item?.outcome === 'rejected' ? 'error' : 'added'
}

export function silentReference(): string {
  const samples = 2205
  const wav = Buffer.alloc(44 + samples * 2)
  wav.write('RIFF', 0)
  wav.writeUInt32LE(wav.length - 8, 4)
  wav.write('WAVEfmt ', 8)
  wav.writeUInt32LE(16, 16)
  wav.writeUInt16LE(1, 20)
  wav.writeUInt16LE(1, 22)
  wav.writeUInt32LE(22050, 24)
  wav.writeUInt32LE(44100, 28)
  wav.writeUInt16LE(2, 32)
  wav.writeUInt16LE(16, 34)
  wav.write('data', 36)
  wav.writeUInt32LE(samples * 2, 40)
  return wav.toString('base64')
}

// One item whose target is its only sentence; the first word stays visible on the front.
export function phraseItem(item_id: string, text: string, sentence: object = {}) {
  return {
    item_id,
    target: text,
    explanation: `Meaning of ${text}`,
    sentences: [
      {
        sentence_id: 's1',
        text,
        hidden: [{ text: hiddenPart(text) }],
        meaning: `sense of ${item_id}`,
        hints: [`${item_id} hint`, `${item_id} clue`],
        ...sentence,
      },
    ],
    usage_contexts: ['small talk'],
  }
}

const hiddenPart = (text: string) => text.slice(text.indexOf(' ') + 1).replace(/[.?!]$/, '')
export const frontOf = (text: string) => text.replace(hiddenPart(text), '__________')

export type ExternalPackage = {
  package_id: string
  lessons: { phrases: { item_id: string; sentences: { sentence_id: string }[] }[] }[]
}

// Phrases already known to the library skip their full example and easier puzzle.
export async function skipLearningSteps(page: Page) {
  await expect(await page.request.post('/__test/learned')).toBeOK()
}

// External agents submit complete packages with audio through the API; the browser has no import.
// Most tests are about recall, so phrases arrive past their learning steps unless unmet.
export async function publishPackage(
  page: Page,
  value: ExternalPackage,
  added: number,
  { unmet = false } = {},
) {
  const items = value.lessons.flatMap((lesson) => lesson.phrases)
  const references = Object.fromEntries(
    items.map((item) => [
      item.item_id,
      Object.fromEntries(
        item.sentences.map((sentence) => [sentence.sentence_id, silentReference()]),
      ),
    ]),
  )
  const response = await page.request.post('/api/imports', {
    data: { package: value, references },
  })
  expect(await response.json()).toMatchObject({ status: 'added', added_count: added })
  if (!unmet) await skipLearningSteps(page)
}

export async function importPackage(
  page: Page,
  value: ExternalPackage,
  added: number,
  tap = false,
) {
  await publishPackage(page, value, added)
  const practice = page.getByRole('navigation').getByRole('button', { name: 'Practice' })
  await (tap ? practice.tap() : practice.click())
  await syncPage(page, tap)
}

// The learner's Sync: a change made through the API is shown once every open view re-read it.
export async function syncPage(page: Page, tap = false) {
  const button = page.getByRole('button', { name: 'Sync', exact: true })
  const before = Number(await button.getAttribute('data-syncs'))
  await (tap ? button.tap() : button.click())
  await expect(button).toHaveAttribute('data-syncs', String(before + 1))
}

export function playedMedia(page: Page) {
  return page.evaluate(() => (window as unknown as { __playedUrls?: string[] }).__playedUrls ?? [])
}

export async function phraseId(page: Page, text: string): Promise<string> {
  const found = await page.request.get(`/api/phrases?language=en&query=${encodeURIComponent(text)}`)
  return (await found.json()).items[0].id
}

// The card with this exact text, whichever phrase it belongs to.
export async function sentenceId(page: Page, text: string): Promise<string> {
  const details = await page.request.get(`/api/phrases/${await phraseId(page, text)}`)
  const { sentences } = (await details.json()) as { sentences: { id: string; text: string }[] }
  return sentences.find((sentence) => sentence.text === text)!.id
}

export const referenceUrl = async (page: Page, text: string) =>
  `/api/sentences/${await sentenceId(page, text)}/reference`

export async function savedTakes(page: Page, text: string) {
  const id = await sentenceId(page, text)
  return (await (await page.request.get(`/api/sentences/${id}/recordings?limit=100`)).json()).items
}

export const phraseSearch = (page: Page) =>
  page.getByRole('searchbox', { name: 'Search phrases or concepts' })

// A row is named by its target and, when it differs, the matching sentence after it.
export const libraryPhrase = (page: Page, text: string) =>
  page.getByRole('list', { name: 'Phrases' }).getByRole('button', {
    name: new RegExp(`(^|\\s)${text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}$`),
  })

export async function revealAnswer(page: Page, tap = false) {
  const show = page.getByRole('button', { name: 'Reveal', exact: true })
  const answer = page.getByTestId('practice-phrase')
  await expect(show.or(answer)).toBeVisible()
  if (!(await show.count())) return
  await (tap ? show.tap() : show.click())
  // The back moves the audio controls; a click aimed at the front could land on Ref instead.
  await expect(answer).toBeVisible()
}

// Finishes an ungraded step: the full example, or an easier puzzle once it is revealed.
export async function continueStep(page: Page) {
  await revealAnswer(page)
  const next = page.getByRole('button', { name: 'Continue', exact: true })
  await next.click()
  await expect(next).toHaveCount(0)
}

export async function rateNew(page: Page, tap = false, wait = true, rating = 'Again') {
  await revealAnswer(page, tap)
  const answer = page.getByTestId('practice-phrase')
  const grade = page.getByRole('button', { name: rating, exact: true })
  await (tap ? grade.tap() : grade.click())
  if (wait) await expect(answer).toHaveCount(0)
}

// Midday keeps whole-day returns on the same learning day across a daylight-saving change.
export function middayTomorrow() {
  const instant = new Date(Date.now() + 24 * 3600 * 1000)
  instant.setUTCHours(11, 0, 0, 0)
  return instant.toISOString()
}

export const coachField = (page: Page) =>
  page.getByRole('textbox', { name: 'Phrase or word for Coach' })

export async function nameFirstCoachLesson(page: Page, name = 'Coach practice') {
  const lessonName = page.getByRole('textbox', { name: 'Lesson name', exact: true })
  const lessons = page.getByRole('combobox', { name: 'Lesson', exact: true })
  await expect(lessonName.or(lessons)).toBeVisible()
  if (await lessonName.isVisible()) await lessonName.fill(name)
}

// A change made behind the page's back stays invisible to its stored reads, as for a learner
// who has not pressed Sync; tests that rely on such a change drop those reads explicitly.
export async function forgetClientReads(page: Page) {
  if (!page.url().startsWith('http')) return
  await page.evaluate(() => {
    for (const key of Object.keys(localStorage))
      if (key.startsWith('phrase-gym:read:')) localStorage.removeItem(key)
    // An answer still on its way is stored after this, and only a new stamp makes it outdated.
    for (const topic of ['practice', 'facts', 'lessons', 'coach', 'settings'])
      localStorage.setItem(`phrase-gym:topic:${topic}`, crypto.randomUUID())
  })
}

// Opens the page as a browser that has stored nothing yet. Going to an address that differs only
// after '#' is a same-document jump, so the page is always reloaded.
export async function reloadFresh(page: Page, url?: string) {
  await forgetClientReads(page)
  if (url) await page.goto(url)
  await page.reload()
}

// Only the server's clock moves, so the page's stored reads cannot see the new time.
export async function moveServerClock(page: Page, instant: string) {
  await expect(await page.request.post(`/__test/clock/${instant}`)).toBeOK()
  await forgetClientReads(page)
}

export type JournalTake = { sentence_id: string; status: string; complete: boolean }

// The takes this browser still keeps for itself.
export function journalTakes(page: Page): Promise<JournalTake[]> {
  return page.evaluate(async () => {
    const db = await new Promise<IDBDatabase>((resolve, reject) => {
      const request = indexedDB.open('phrase-gym.bank.v1', 1)
      request.onsuccess = () => resolve(request.result)
      request.onerror = () => reject(request.error)
    })
    const takes = await new Promise<JournalTake[]>((resolve, reject) => {
      const range = IDBKeyRange.bound('take:', 'take:\uffff')
      const request = db.transaction('journal').objectStore('journal').getAll(range)
      request.onsuccess = () => resolve(request.result)
      request.onerror = () => reject(request.error)
    })
    db.close()
    return takes.map(({ sentence_id, status, complete }) => ({ sentence_id, status, complete }))
  })
}

// Settings save on each change; waits for that change's own request to be accepted.
export async function savingSettings(page: Page, change: () => Promise<unknown>) {
  const saved = page.waitForResponse(
    (response) =>
      response.url().endsWith('/api/settings') && response.request().method() === 'PATCH',
  )
  await change()
  const response = await saved
  expect(response.ok()).toBe(true)
}
