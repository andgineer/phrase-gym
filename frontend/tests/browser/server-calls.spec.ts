import { mkdtemp, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import type { Page } from '@playwright/test'
import { expect, test } from './fixtures'
import {
  coachField,
  libraryPhrase,
  nameFirstCoachLesson,
  phraseItem,
  publishPackage,
  referenceUrl,
  silentReference,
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
const opening = [
  'GET /health',
  'GET /languages',
  'GET /settings',
  lessons('en'),
  ...counts('en'),
].sort()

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

  // Practice changes these three; everything else is still on the device.
  await calls.ignore()
  await showTab(page, 'Practice')
  await reopen(page)
  await returnToApp(page)
  expect(await calls.take()).toEqual([lessons('en'), ...counts('en')].sort())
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
