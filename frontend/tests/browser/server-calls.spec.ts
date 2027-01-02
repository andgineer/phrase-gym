import { mkdtemp, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import type { Page } from '@playwright/test'
import { installFakeMedia } from './fake-media'
import { expect, test } from './fixtures'
import {
  coachField,
  journalTakes,
  libraryPhrase,
  nameFirstCoachLesson,
  phraseItem,
  publishPackage,
  referenceUrl,
  silentReference,
  skipLearningSteps,
  syncPage,
} from './helpers'
import { setSettings } from './practice-api'
import { serverCalls } from './server-calls'
import { silencePlayback } from './silent-playback'

const course = (language: 'en' | 'de', texts: string[]) => ({
  format: 'phrase-gym.package',
  version: 4,
  package_id: `calls-${language}`,
  source_id: `calls-${language}`,
  source_label: 'Course',
  learning_language: language,
  meaning_language: language === 'en' ? 'en' : 'ru',
  lessons: [
    {
      lesson_id: 'unit',
      title: `Unit ${language}`,
      phrases: texts.map((text, index) => phraseItem(`item-${index}`, text)),
    },
  ],
})
const english = ['So far, so good.', 'Nice to meet you.', 'That works for me.']
const german = ['Bis jetzt läuft alles.', 'Freut mich sehr.']

const lessons = (language: string) => `GET /lessons?language=${language}&query=&offset=0&limit=20`
const phrases = (language: string) => `GET /phrases?language=${language}&offset=0&limit=20`
const counts = (language: string) => [
  `GET /practice/facts?language=${language}`,
  `GET /practice/today?language=${language}`,
]
const opening = ['GET /languages', 'GET /settings', lessons('en'), ...counts('en')].sort()

// WebKit's private contexts drop stored audio with each document; the learner's browser does not.
const persistentTest = test.extend({
  context: async ({ playwright, browserName, baseURL, launchOptions }, use) => {
    const profile = await mkdtemp(join(tmpdir(), 'phrase-gym-profile-'))
    const browser = playwright[browserName]
    const context = await browser.launchPersistentContext(profile, { ...launchOptions, baseURL })
    await silencePlayback(context)
    await use(context)
    await context.close()
    await rm(profile, { recursive: true, force: true })
  },
})

const button = (page: Page, name: string) => page.getByRole('button', { name, exact: true })
const start = (page: Page) => button(page, 'Start')
const answer = (page: Page) => page.getByTestId('practice-phrase')
const listed = (page: Page) => page.getByRole('list', { name: 'Phrases' }).getByRole('listitem')

async function open(page: Page) {
  await page.goto('/')
  await expect(start(page)).toBeEnabled()
}

// A new document, as when the installed app was closed meanwhile.
async function reopen(page: Page) {
  await page.goto('about:blank')
  await open(page)
}

async function returnToApp(page: Page) {
  await page.evaluate(() => {
    document.dispatchEvent(new Event('visibilitychange'))
    window.dispatchEvent(new Event('focus'))
    window.dispatchEvent(new Event('pageshow'))
  })
}

async function showTab(page: Page, name: string) {
  const tab = page.getByRole('navigation', { name: 'Pages' }).getByRole('button', { name })
  await tab.click()
  await expect(tab).toHaveAttribute('aria-current', 'page')
  if (name === 'Practice') await expect(start(page)).toBeEnabled()
  if (name === 'Library') await expect(listed(page).first()).toBeVisible()
}

// The reference plays by itself after Reveal and then hands the microphone back.
async function heard(page: Page) {
  await expect(button(page, 'Stop playback')).toBeVisible()
  await expect(button(page, 'Record a take')).toBeVisible()
}

test.beforeEach(async ({ page }) => {
  await publishPackage(page, course('en', english), 3, { unmet: true })
  await publishPackage(page, course('de', german), 2, { unmet: true })
  await expect(await page.request.post('/api/languages/de/show')).toBeOK()
  await setSettings(page, { autoplay_reference_on_reveal: true, daily_new_limit: 3 })
})

test('opening the app again and returning to it ask for nothing', async ({
  page,
  workerServer,
}) => {
  const calls = serverCalls(page, workerServer.logs)
  await calls.ignore()
  await open(page)
  expect(await calls.take()).toEqual(opening)
  await reopen(page)
  await returnToApp(page)
  await expect(start(page)).toBeEnabled()
  expect(await calls.take()).toEqual([])
})

test('tabs and languages load each list once', async ({ page, workerServer }) => {
  const calls = serverCalls(page, workerServer.logs)
  await open(page)
  await calls.ignore()
  for (const name of [
    'Library',
    'Practice',
    'Library',
    'Coach',
    'Practice',
    'Library',
    'Settings',
    'Practice',
  ])
    await showTab(page, name)
  expect(await calls.take()).toEqual(
    [
      phrases('en'),
      'GET /coach/inbox',
      'GET /lessons/destinations?language=en',
      'GET /languages',
      'GET /settings/return-paces',
    ].sort(),
  )

  const switches = ['German', 'English', 'German', 'English', 'German', 'English', 'German']
  for (const name of switches) {
    await button(page, name).click()
    await expect(start(page)).toBeEnabled()
  }
  expect(await calls.take()).toEqual([lessons('de'), ...counts('de')].sort())

  await showTab(page, 'Library')
  for (const name of switches.slice(1)) {
    await button(page, name).click()
    await expect(listed(page)).toHaveCount(name === 'German' ? 2 : 3)
  }
  expect(await calls.take()).toEqual([phrases('de')])

  // A chosen lesson is named by the kept list; only its own phrases are new to the device.
  await page.getByRole('combobox', { name: 'Lesson', exact: true }).click()
  await page.getByRole('option', { name: /^Unit de/ }).click()
  await expect(listed(page)).toHaveCount(2)
  await showTab(page, 'Practice')
  await showTab(page, 'Library')
  await expect(page.getByRole('combobox', { name: 'Lesson' })).toHaveValue('Unit de · Course')
  const chosen = await calls.take()
  expect(chosen.filter((call) => call.startsWith('GET /lessons'))).toEqual([])
  expect(chosen.filter((call) => call.startsWith('GET /phrases'))).toHaveLength(1)
})

test('five cards cost one call per action and one per sentence heard', async ({
  page,
  workerServer,
}) => {
  const calls = serverCalls(page, workerServer.logs)
  await open(page)
  await calls.ignore()
  await start(page).click()
  await expect(answer(page)).toBeVisible()
  expect(await calls.take()).toEqual(['POST /practice/daily'])

  const sentences: string[] = []
  let puzzles = 0
  for (let index = 0; index < 5; index++) {
    const reveal = button(page, 'Reveal')
    await expect(reveal.or(answer(page))).toBeVisible()
    if (await reveal.isVisible()) {
      puzzles++
      await reveal.click()
      await heard(page)
      sentences.push(await answer(page).innerText())
    }
    const next = button(page, 'Continue').or(button(page, 'Good'))
    const previous = page.locator('.card-content')
    const shown = await previous.elementHandle()
    await next.click()
    await expect.poll(() => shown!.evaluate((element) => element.isConnected)).toBe(false)
  }
  expect(puzzles).toBe(2)
  const practised = await calls.take()
  const references: string[] = []
  for (const sentence of sentences)
    references.push(`GET ${(await referenceUrl(page, sentence)).replace('/api', '')}`)
  expect(practised).toEqual(
    [
      ...Array<string>(5).fill('POST /practice/complete'),
      ...Array<string>(2).fill('POST /practice/reveal'),
      ...references,
    ].sort(),
  )

  await calls.ignore()
  // The steps brought the counts they changed, and everything else is still on the device.
  await showTab(page, 'Practice')
  await showTab(page, 'Library')
  await showTab(page, 'Practice')
  await reopen(page)
  await returnToApp(page)
  await expect(page.locator('.waiting-counts')).toHaveText('0 due3 new')
  expect(await calls.take()).toEqual([phrases('en')])
})

test('graded cards bring the facts that the entry then shows', async ({ page, workerServer }) => {
  await skipLearningSteps(page)
  const calls = serverCalls(page, workerServer.logs)
  await open(page)
  await calls.ignore()
  await start(page).click()
  for (let index = 0; index < 3; index++) {
    await button(page, 'Reveal').click()
    await heard(page)
    await button(page, 'Good').click()
    await expect(answer(page)).toHaveCount(0)
  }
  const shown = async () => {
    await expect(page.getByTestId('today-title')).toHaveText('Today — 3 new')
    await expect(page.getByTestId('library')).toHaveText('3 later')
    await expect(page.locator('.start-summary')).toContainText("Today's practice is complete.")
  }
  await shown()
  await page.goto('about:blank')
  await page.goto('/')
  await shown()
  const made = (await calls.take()).filter((call) => !call.endsWith('/reference'))
  expect(made).toEqual(
    [
      'POST /practice/daily',
      ...Array<string>(3).fill('POST /practice/complete'),
      ...Array<string>(3).fill('POST /practice/reveal'),
    ].sort(),
  )
})

test('days later only the counts that time changes are read again', async ({
  page,
  workerServer,
}) => {
  const calls = serverCalls(page, workerServer.logs)
  await open(page)
  await showTab(page, 'Library')
  await showTab(page, 'Settings')
  await calls.ignore()
  const later = new Date(Date.now() + 9 * 24 * 3600 * 1000)
  await expect(await page.request.post(`/__test/clock/${later.toISOString()}`)).toBeOK()
  await page.clock.setFixedTime(later)
  await reopen(page)
  await showTab(page, 'Library')
  await showTab(page, 'Settings')
  // Settings always counts each language's phrases anew, because it offers deletion.
  expect(await calls.take()).toEqual(['GET /languages', ...counts('en')].sort())
})

test('a change made elsewhere arrives with the next answer and reloads a list once opened', async ({
  page,
  workerServer,
}) => {
  const calls = serverCalls(page, workerServer.logs)
  await open(page)
  await showTab(page, 'Library')
  await expect(listed(page)).toHaveCount(3)
  await showTab(page, 'Practice')
  await calls.ignore()

  const elsewhere = { ...course('en', ['By and large, it worked.']), package_id: 'elsewhere' }
  await publishPackage(page, { ...elsewhere, source_id: 'elsewhere' } as never, 1, { unmet: true })
  await calls.ignore()
  await showTab(page, 'Library')
  await showTab(page, 'Practice')
  await returnToApp(page)
  expect(await calls.take()).toEqual([])

  // Any answer brings the news; only what is opened afterwards is read again, and only once.
  await start(page).click()
  await expect(answer(page)).toBeVisible()
  expect(await calls.take()).toEqual(['POST /practice/daily'])
  await showTab(page, 'Library')
  await expect(listed(page)).toHaveCount(4)
  expect(await calls.take()).toEqual([lessons('en'), phrases('en')].sort())
  await showTab(page, 'Practice')
  expect(await calls.take()).toEqual(counts('en').sort())
  await showTab(page, 'Library')
  await reopen(page)
  expect(await calls.take()).toEqual(['GET /languages', 'GET /settings'])
  await reopen(page)
  expect(await calls.take()).toEqual([])
})

test('a new application version costs no request and keeps the card and an unsent take', async ({
  page,
  workerServer,
}) => {
  await installFakeMedia(page)
  const calls = serverCalls(page, workerServer.logs)
  await open(page)
  await start(page).click()
  await expect(answer(page)).toBeVisible()
  let upgraded = false
  await page.route('**/api/**', async (route) => {
    const path = new URL(route.request().url()).pathname
    if (path === '/api/recordings' && !upgraded) return route.abort()
    if (!upgraded) return route.continue()
    const response = await route.fetch()
    await route.fulfill({
      response,
      headers: { ...response.headers(), 'phrase-gym-version': '99.0.0' },
    })
  })
  await button(page, 'Record a take').click()
  await button(page, 'Stop recording').click()
  await expect
    .poll(async () => (await journalTakes(page)).map((take) => take.status))
    .toEqual(['pending'])
  await calls.ignore()
  await page.evaluate(() => Object.assign(window, { sameDocument: true }))

  upgraded = true
  await button(page, 'Continue').click()
  await expect(page.locator('.app-version')).toHaveText('v99.0.0')
  await expect(button(page, 'Reveal')).toBeVisible()
  expect(await page.evaluate(() => 'sameDocument' in window)).toBe(true)
  const made = await calls.take()
  expect(made.filter((call) => call !== 'POST /recordings')).toEqual(['POST /practice/complete'])
  await showTab(page, 'Practice')
  await expect.poll(async () => (await journalTakes(page)).length).toBe(0)
  await calls.ignore()
  await showTab(page, 'Library')
  expect(await calls.take()).toEqual([phrases('en')])
})

persistentTest(
  'a heard sentence plays from the device until it is deleted',
  async ({ page, workerServer }) => {
    const calls = serverCalls(page, workerServer.logs)
    const sentence = english[0]!
    const reference = await referenceUrl(page, sentence)
    const details = page.locator('section.phrase-details')
    const play = async () => {
      await page.goto('/#en/library')
      await libraryPhrase(page, sentence).click()
      const ended = page.evaluate(
        () =>
          new Promise((resolve) => {
            const nativePlay = HTMLMediaElement.prototype.play
            HTMLMediaElement.prototype.play = function () {
              this.addEventListener('ended', () => resolve(true), { once: true })
              return nativePlay.call(this)
            }
          }),
      )
      await details.getByRole('button', { name: 'Ref', exact: true }).click()
      expect(await ended).toBe(true)
    }
    const kept = () =>
      page.evaluate(async () => {
        const store = await caches.open('phrase-gym:reference-audio')
        return (await store.keys()).map((request) => new URL(request.url).pathname)
      })
    const downloads = async () => (await calls.take()).filter((call) => call.endsWith('/reference'))

    await calls.ignore()
    await play()
    expect(await downloads()).toEqual([`GET ${reference.replace('/api', '')}`])
    await page.goto('about:blank')
    await play()
    await syncPage(page)
    await page.goto('about:blank')
    await play()
    expect(await downloads()).toEqual([])
    expect(await kept()).toEqual([reference])

    await details.getByRole('button', { name: 'More actions' }).click()
    await details.getByRole('button', { name: 'Delete phrase…' }).click()
    await button(page, 'Delete permanently').click()
    await expect(listed(page)).toHaveCount(2)
    await expect.poll(kept).toEqual([])
  },
)

test.describe('while Coach prepares', () => {
  test.use({ coachEnabled: false })

  test('the finished phrase appears in the Library without Sync', async ({ page }) => {
    await page.goto('/#en/coach')
    await nameFirstCoachLesson(page)
    await coachField(page).fill('by and large')
    await button(page, 'Send').click()
    await expect(page.getByText('Saved for Coach.')).toBeVisible()
    await showTab(page, 'Library')
    await expect(listed(page)).toHaveCount(3)

    const work = await (await page.request.post('/api/imports/coach/next')).json()
    const published = await page.request.post(`/api/imports/${work.package_id}/result`, {
      data: {
        result_id: work.package_id,
        phrase: {
          ...phraseItem('by-and-large', 'By and large, it worked.'),
          item_id: work.package_id,
        },
        references: { s1: silentReference() },
      },
    })
    await expect(published).toBeOK()
    await showTab(page, 'Practice')
    await showTab(page, 'Library')
    await expect(libraryPhrase(page, 'By and large, it worked.')).toBeVisible()
  })
})
