import type { Page } from '@playwright/test'
import { installFakeMedia } from './fake-media'
import { finishDaily } from './practice-api'
import { expect, test } from './fixtures'
import {
  rateNew,
  revealAnswer,
  importPackage,
  publishPackage,
  playedMedia,
  savedTakes,
  moveServerClock,
  phraseItem,
} from './helpers'

const phrase = (item_id: string, text: string, sentence: object = {}) => ({
  ...phraseItem(item_id, text, sentence),
  detailed_explanation: `Longer help for ${text}`,
})
const dailyPackage = {
  format: 'phrase-gym.package',
  version: 4,
  package_id: 'daily-browser-v1',
  source_id: 'daily-browser-source',
  source_label: 'Daily course',
  learning_language: 'en',
  meaning_language: 'en',
  lessons: [
    {
      lesson_id: 'small-talk',
      title: 'Small talk',
      phrases: [
        phrase('so-far', 'So far, so good.', { hints: ['far', 'so … good'] }),
        phrase('nice', 'Nice to meet you.'),
      ],
    },
  ],
}
const card = (page: Page) => page.locator('article.practice-card')
const modeLine = (page: Page) => page.getByTestId('mode-line')

async function rateBothThenReturnTomorrow(page: Page) {
  await publishPackage(page, dailyPackage, 2)
  await finishDaily(page)
  const tomorrow = new Date(Date.now() + 26 * 3600 * 1000).toISOString()
  await moveServerClock(page, tomorrow)
  await page.goto('/')
}

test.beforeEach(async ({ page }) => installFakeMedia(page))

test('an answer on its way while the clock moves does not count as tomorrow', async ({ page }) => {
  await publishPackage(page, dailyPackage, 2)
  await finishDaily(page)
  let release = () => {}
  const held = new Promise<void>((resolve) => (release = resolve))
  let answered = () => {}
  const fetched = new Promise<void>((resolve) => (answered = resolve))
  await page.route('**/api/practice/today?*', async (route) => {
    const response = await route.fetch()
    answered()
    await held
    await route.fulfill({ response })
  })
  await page.goto('/')
  await fetched
  // Facts answered after the move would rightly replace the held answer with tomorrow's.
  await expect(page.getByRole('region', { name: 'Practice facts' })).toBeVisible()
  await moveServerClock(page, new Date(Date.now() + 26 * 3600 * 1000).toISOString())
  release()
  await expect(page.getByText(/Next due: /).first()).toBeVisible()
  await page.unrouteAll({ behavior: 'wait' })
  await page.reload()
  await expect(page.getByRole('button', { name: 'Start', exact: true })).toBeEnabled()
})

test('silent Daily resumes a revealed card, rates and skips with automatic advance', async ({
  page,
}) => {
  await page.goto('/')
  await importPackage(page, dailyPackage, 2)
  await expect(card(page)).toHaveCount(0)
  await expect(page.getByTestId('lesson-counts')).toHaveText('0 due · 2 new')
  await page.getByRole('button', { name: 'Start', exact: true }).click()
  await expect(modeLine(page)).toHaveText('1 / 5 new')
  await expect(page.getByTestId('practice-phrase')).toHaveCount(0)
  await expect(card(page).locator('.practice-prompt')).toBeVisible()
  await expect(card(page).getByRole('button', { name: 'Next' })).toHaveCount(0)
  await expect(card(page).getByRole('button', { name: 'Again' })).toHaveCount(0)
  await rateNew(page, false, true, 'Hard')
  await expect(modeLine(page)).toHaveText('2 / 5 new')
  await rateNew(page, false, true, 'Hard')
  await expect(page.getByTestId('lesson-counts')).toHaveText(/^Nothing waiting today · Next due: /)

  const tomorrow = new Date(Date.now() + 26 * 3600 * 1000).toISOString()
  await moveServerClock(page, tomorrow)
  await page.reload()
  await expect(page.getByTestId('lesson-counts')).toHaveText('2 due · 0 new')
  await expect(card(page)).toHaveCount(0)
  await page.getByRole('button', { name: 'Start', exact: true }).click()
  await expect(modeLine(page)).toHaveText('1 / 20 due')
  await expect(page.getByTestId('practice-phrase')).toHaveCount(0)
  await expect(card(page).locator('.practice-prompt')).toHaveText('Nice __________.')
  await expect(card(page)).toContainText('sense of nice')
  await expect(card(page).getByText(/^Hint: (nice hint|nice clue)$/)).toBeVisible()
  await expect(card(page)).not.toContainText('Nice to meet you.')
  await card(page).getByRole('button', { name: 'Reveal' }).click()
  await expect(page.getByTestId('practice-phrase')).toHaveText('Nice to meet you.')

  await page.reload()
  await expect(card(page)).toHaveCount(0)
  await page.getByRole('button', { name: 'Start', exact: true }).click()
  await expect(page.getByTestId('practice-phrase')).toHaveText('Nice to meet you.')
  await page.getByRole('button', { name: 'Good' }).click()
  await expect(modeLine(page)).toHaveText('2 / 20 due')
  await expect(page.getByTestId('practice-phrase')).toHaveCount(0)
  await card(page).getByRole('button', { name: 'Reveal', exact: true }).click()
  await card(page).getByRole('button', { name: 'More explanation ▾' }).click()
  await expect(page.getByTestId('practice-phrase')).toHaveText('So far, so good.')
  await expect(card(page).getByText('Longer help for So far, so good.')).toBeVisible()
  await page.getByRole('button', { name: 'Skip' }).click()
  await expect(card(page)).toHaveCount(0)
  await expect(page.getByTestId('lesson-counts')).toHaveText('1 due · 0 new')
})

test('recorded Daily keeps front and rehearsal takes and saves late uploads to their phrase', async ({
  page,
}) => {
  await rateBothThenReturnTomorrow(page)
  await page.getByRole('button', { name: 'Start', exact: true }).click()
  await expect(page.getByTestId('practice-phrase')).toHaveCount(0)
  await card(page).getByRole('button', { name: 'Record a take' }).click()
  await card(page).getByRole('button', { name: 'Stop recording' }).click()
  await expect(page.getByTestId('practice-phrase')).toHaveText('Nice to meet you.')
  await expect.poll(() => playedMedia(page)).toEqual([expect.stringMatching(/\/reference$/)])
  await page.evaluate(() =>
    (window as unknown as { __playedMedia: HTMLMediaElement[] }).__playedMedia[0]!.dispatchEvent(
      new Event('ended'),
    ),
  )
  await expect
    .poll(() => playedMedia(page))
    .toEqual([expect.stringMatching(/\/reference$/), expect.stringMatching(/^blob:/)])
  await page.evaluate(() =>
    (window as unknown as { __playedMedia: HTMLMediaElement[] }).__playedMedia
      .at(-1)!
      .dispatchEvent(new Event('ended')),
  )
  await expect(card(page).getByRole('button', { name: 'Mine' })).toBeVisible()
  await expect(card(page).getByRole('button', { name: 'Compare' })).toBeVisible()

  let releaseUpload!: () => void
  const uploadHeld = new Promise<void>((resolve) => (releaseUpload = resolve))
  let uploadRequested = false
  await page.route('**/api/recordings', async (route) => {
    if (route.request().method() === 'POST') {
      uploadRequested = true
      await uploadHeld
    }
    await route.continue()
  })
  await card(page).getByRole('button', { name: 'Record a take' }).click()
  await expect(card(page).getByRole('button', { name: 'Stop recording' })).toBeVisible()
  await page.getByRole('button', { name: 'Hard' }).click()
  await expect(modeLine(page)).toHaveText('2 / 20 due')
  await expect(page.getByTestId('practice-phrase')).toHaveCount(0)
  await expect(card(page).getByRole('button', { name: 'Record a take' })).toBeVisible()
  await expect.poll(() => uploadRequested).toBe(true)
  releaseUpload()
  await expect.poll(async () => (await savedTakes(page, 'Nice to meet you.')).length).toBe(2)
  const takes = await savedTakes(page, 'Nice to meet you.')
  expect(takes).toHaveLength(2)
  expect(takes.map((take: { mode: string; kind: string }) => [take.mode, take.kind])).toEqual([
    ['daily', 'recall'],
    ['daily', 'recall'],
  ])
  expect(takes.every((take: { answer: string }) => take.answer === 'Nice to meet you.')).toBe(true)
  await expect(modeLine(page)).toHaveText('2 / 20 due')
})

test('Delete on a revealed back confirms, then advances without a grade', async ({ page }) => {
  await rateBothThenReturnTomorrow(page)
  await page.getByRole('button', { name: 'Start', exact: true }).click()
  await card(page).getByRole('button', { name: 'Reveal' }).click()
  await page.getByRole('button', { name: 'More actions' }).click()
  await page.getByRole('button', { name: 'Delete phrase…' }).click()
  const confirm = page.getByRole('dialog', { name: 'Delete “Nice to meet you.”?' })
  await confirm.getByRole('button', { name: 'Cancel' }).click()
  await expect(page.getByTestId('practice-phrase')).toHaveText('Nice to meet you.')
  await page.getByRole('button', { name: 'More actions' }).click()
  await page.getByRole('button', { name: 'Delete phrase…' }).click()
  await confirm.getByRole('button', { name: 'Delete permanently' }).click()
  await expect(modeLine(page)).toHaveText('1 / 20 due')
  await expect(card(page).locator('.practice-prompt')).toHaveText('So __________.')
})

test.describe('mobile', () => {
  test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true })

  test('mobile Daily controls fit and respond to taps', async ({ page }) => {
    await rateBothThenReturnTomorrow(page)
    await page.getByRole('button', { name: 'Start', exact: true }).tap()
    await revealAnswer(page, true)
    await card(page).getByRole('button', { name: 'Record a take' }).tap()
    await card(page).getByRole('button', { name: 'Stop recording' }).tap()
    await expect(card(page).getByRole('button', { name: 'Mine' })).toBeEnabled()
    await expect.poll(async () => (await playedMedia(page)).length).toBe(1)
    const before = (await playedMedia(page)).length
    await card(page).getByRole('button', { name: 'Compare' }).tap()
    await expect
      .poll(async () => (await playedMedia(page)).slice(before))
      .toEqual([expect.stringMatching(/\/reference$/)])
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
    await card(page).getByRole('button', { name: 'Stop playback' }).tap()
    for (const name of ['Again', 'Hard', 'Good', 'Easy', 'Skip', 'Record a take'])
      await expect(card(page).getByRole('button', { name })).toBeInViewport({ ratio: 0.5 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
    await card(page).getByRole('button', { name: 'Again' }).tap()
    await expect(modeLine(page)).toHaveText('2 / 20 due')
  })
})

test('Easy uses the fourth FSRS rating and persists in practice facts', async ({ page }) => {
  await rateBothThenReturnTomorrow(page)
  await page.getByRole('button', { name: 'Start', exact: true }).click()
  await expect(card(page).getByRole('button', { name: 'Easy', exact: true })).toHaveCount(0)
  await card(page).getByRole('button', { name: 'Reveal', exact: true }).click()
  for (const name of ['Again', 'Hard', 'Good', 'Easy'])
    await expect(card(page).getByRole('button', { name, exact: true })).toBeVisible()
  await card(page).getByRole('button', { name: 'Easy', exact: true }).click()
  await expect(modeLine(page)).toHaveText('2 / 20 due')
  const response = await page.request.get('/api/practice/facts?language=en')
  const facts = await response.json()
  expect(facts.today.easy).toBe(1)
  expect(facts.work.easy).toBe(1)
  await page.reload()
  await expect(page.getByTestId('today-ratings')).toHaveText('1 Easy')
})

test('passing a new card leaves its slot free and offers it again on Start', async ({ page }) => {
  await page.goto('/')
  await importPackage(page, dailyPackage, 2)
  await page.getByRole('button', { name: 'Start', exact: true }).click()
  await expect(modeLine(page)).toHaveText('1 / 5 new')
  await expect(page.getByTestId('practice-phrase')).toHaveCount(0)
  await card(page).getByRole('button', { name: 'Reveal', exact: true }).click()
  await card(page).getByRole('button', { name: 'More explanation ▾' }).click()
  await expect(page.getByTestId('practice-phrase')).toHaveText('So far, so good.')
  await card(page).getByRole('button', { name: 'Skip', exact: true }).click()
  await expect(modeLine(page)).toHaveText('1 / 5 new')
  await expect(page.getByTestId('practice-phrase')).toHaveCount(0)
  await rateNew(page)
  await expect(card(page)).toHaveCount(0)
  const response = await page.request.get('/api/practice/facts?language=en')
  const facts = await response.json()
  expect(facts.today).toMatchObject({ new_attempts: 1, recalls: 0, not_yet: 1 })
  expect(facts.library).toMatchObject({ new_count: 1, later_count: 1, due_count: 0 })
  await page.getByRole('button', { name: 'Start', exact: true }).click()
  await expect(modeLine(page)).toHaveText('2 / 5 new')
  await card(page).getByRole('button', { name: 'Reveal' }).click()
  await expect(page.getByTestId('practice-phrase')).toHaveText('So far, so good.')
})

test('Delete is available before reveal and keeps the answer hidden in confirmation', async ({
  page,
}) => {
  await page.goto('/')
  await importPackage(page, dailyPackage, 2)
  await page.getByRole('button', { name: 'Start', exact: true }).click()
  const more = page.getByRole('button', { name: 'More actions' })
  const remove = page.getByRole('button', { name: 'Delete phrase…' })
  const confirm = page.getByRole('dialog', { name: 'Delete this phrase?' })
  const prompt = card(page).locator('.practice-prompt')
  const shown = await prompt.innerText()
  await more.click()
  await remove.click()
  await expect(confirm).toBeVisible()
  await expect(confirm).not.toContainText('So far, so good.')
  await confirm.getByRole('button', { name: 'Cancel' }).click()
  await expect(prompt).toHaveText(shown)
  await expect(page.getByTestId('practice-phrase')).toHaveCount(0)
  await more.click()
  await remove.click()
  await confirm.getByRole('button', { name: 'Delete permanently' }).click()
  await expect(card(page).locator('.practice-prompt')).toHaveText('Nice __________.')
})

test('deleting a reviewed graded phrase keeps its history and the current card', async ({
  page,
}) => {
  await page.goto('/')
  await importPackage(page, dailyPackage, 2)
  await page.getByRole('button', { name: 'Start', exact: true }).click()
  await revealAnswer(page)
  const answer = page.getByTestId('practice-phrase')
  await expect(answer).toHaveText('So far, so good.')
  await card(page).getByRole('button', { name: 'Good', exact: true }).click()
  await expect(answer).toHaveCount(0)
  const previous = card(page).getByRole('button', { name: 'Previous card', exact: true })
  await expect(previous).toBeEnabled()
  const current = async () => (await page.request.get('/api/practice/current?language=en')).json()
  const before = await current()
  await previous.click()
  await expect(answer).toHaveText('So far, so good.')
  await page.getByRole('button', { name: 'More actions' }).click()
  await page.getByRole('button', { name: 'Delete phrase…' }).click()
  const confirm = page.getByRole('dialog', { name: 'Delete “So far, so good.”?' })
  await confirm.getByRole('button', { name: 'Delete permanently' }).click()
  await expect(answer).toHaveCount(0)
  await expect(previous).toHaveCount(0)
  expect(await current()).toEqual(before)
  const facts = await (await page.request.get('/api/practice/facts?language=en')).json()
  expect(facts.today).toMatchObject({ completions: 1, got_it: 1 })
  expect(facts.work).toMatchObject({ completions: 1, got_it: 1 })
  expect(facts.streak).toMatchObject({ current: 1, best: 1 })
  const history = await page.request.get(
    `/api/practice/studied?language=en&learning_date=${facts.learning_date}`,
  )
  expect((await history.json()).items).toEqual([])
})
