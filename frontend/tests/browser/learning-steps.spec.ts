import type { Page } from '@playwright/test'
import { installFakeMedia } from './fake-media'
import { expect, test } from './fixtures'
import {
  continueStep,
  libraryPhrase,
  phraseItem,
  playedMedia,
  publishPackage,
  referenceUrl,
  reloadFresh,
  revealAnswer,
  savedTakes,
} from './helpers'
import { setSettings } from './practice-api'

const fence = "I'm still on the fence about moving."
const fencePhrase = phraseItem('fence', fence, {
  hidden: [{ text: 'on the fence' }],
  meaning: 'Undecided',
  hints: ['three words'],
  easier: [
    { hidden: [{ text: 'fence' }], hints: ['between two gardens'] },
    { hidden: [{ text: 'on' }], hints: ['a small word'] },
    { hidden: [{ text: 'on' }, { text: 'fence' }], hints: ['o… · f…'] },
  ],
})
const easierFronts = [
  "I'm still on the __________ about moving.",
  "I'm still __________ the fence about moving.",
  "I'm still __________ the __________ about moving.",
]
const numbered = (count: number) =>
  Array.from({ length: count }, (_, index) => phraseItem(`item-${index}`, `Item ${index} is here.`))

const steps = (phrases: object[]) => ({
  format: 'phrase-gym.package',
  version: 4,
  package_id: 'learning-steps-v1',
  source_id: 'learning-steps',
  source_label: 'Steps',
  learning_language: 'en',
  meaning_language: 'en',
  lessons: [{ lesson_id: 'steps', title: 'Steps', phrases: phrases as (typeof fencePhrase)[] }],
})
const publish = (page: Page, phrases: object[]) =>
  publishPackage(page, steps(phrases), phrases.length, { unmet: true })

const card = (page: Page) => page.locator('article.practice-card')
const front = (page: Page) => card(page).locator('.practice-prompt')
const answer = (page: Page) => page.getByTestId('practice-phrase')
const button = (page: Page, name: string) => card(page).getByRole('button', { name, exact: true })
const start = (page: Page) => page.getByRole('button', { name: 'Start', exact: true }).click()
const offered = (page: Page) => page.locator('.waiting-counts')
const facts = async (page: Page) =>
  (await page.request.get('/api/practice/facts?language=en')).json()

async function expectNoRatings(page: Page) {
  for (const name of ['Again', 'Hard', 'Good', 'Easy'])
    await expect(button(page, name)).toHaveCount(0)
}

test.beforeEach(async ({ page }) => installFakeMedia(page))

test('a single new phrase goes from its full example to its first grade', async ({ page }) => {
  await publish(page, [fencePhrase])
  await page.goto('/')
  await start(page)

  await expect(answer(page)).toHaveText(fence)
  await expect(answer(page).locator('mark')).toHaveText('on the fence')
  await expect(card(page)).toContainText('Undecided')
  await expect(card(page).locator('.hint')).toHaveCount(0)
  await expect(button(page, 'Reveal')).toHaveCount(0)
  await expectNoRatings(page)
  await button(page, 'Ref').click()
  await expect
    .poll(() => playedMedia(page))
    .toEqual([expect.stringContaining(await referenceUrl(page, fence))])
  await button(page, 'Stop playback').click()
  await button(page, 'Record a take').click()
  await button(page, 'Stop recording').click()
  await expect(button(page, 'Compare')).toBeEnabled()
  await expect.poll(async () => (await savedTakes(page, fence)).length).toBe(1)
  await continueStep(page)

  const puzzle = await front(page).innerText()
  expect(easierFronts).toContain(puzzle)
  await expect(card(page).locator('.hint')).toHaveText(
    /^Hint: (between two gardens|a small word|o… · f…)$/,
  )
  await expect(answer(page)).toHaveCount(0)
  await expect(button(page, 'Continue')).toHaveCount(0)
  await revealAnswer(page)
  await expect(answer(page)).toHaveText(fence)
  await expect(answer(page).locator('mark')).toHaveCount(0)
  await expectNoRatings(page)
  await continueStep(page)

  await expect(front(page)).toHaveText("I'm still __________ about moving.")
  await expect(card(page).locator('.hint')).toHaveText('Hint: three words')
  await expect(page.getByTestId('mode-line')).toHaveText('1 / 5 new')
  expect((await facts(page)).today).toMatchObject({ completions: 0, recordings: 1 })

  // Finished steps stay available to look back at, and never offer a grade.
  await button(page, 'Previous card').click()
  await expect(answer(page)).toHaveText(fence)
  await expect(answer(page).locator('mark')).toHaveCount(0)
  await expectNoRatings(page)
  await expect(button(page, 'Continue')).toHaveCount(0)
  await button(page, 'Previous card').click()
  await expect(answer(page).locator('mark')).toHaveText('on the fence')
  await button(page, 'Next card').click()
  await button(page, 'Next card').click()

  await expect(front(page)).toHaveText("I'm still __________ about moving.")
  await revealAnswer(page)
  await expect(button(page, 'Continue')).toHaveCount(0)
  await expect(button(page, 'Easy').locator('..')).toContainText(/\dd/)
  await button(page, 'Good').click()
  await expect(card(page)).toHaveCount(0)
  expect((await facts(page)).today).toMatchObject({ completions: 1, new_attempts: 1, got_it: 1 })
})

test('Practice from the Library uses the same steps and returns to where it stopped', async ({
  page,
}) => {
  await publish(page, [fencePhrase])
  const open = async () => {
    await reloadFresh(page, '/#en/library')
    await libraryPhrase(page, fence).click()
    await page.getByRole('main').getByRole('button', { name: 'Practice', exact: true }).click()
    await expect(card(page)).toBeVisible()
  }
  await open()
  await expect(answer(page).locator('mark')).toHaveText('on the fence')
  await continueStep(page)
  const puzzle = await front(page).innerText()
  expect(easierFronts).toContain(puzzle)
  for (let visit = 0; visit < 3; visit++) {
    await open()
    await expect(front(page)).toHaveText(puzzle)
  }
  await continueStep(page)
  await expect(front(page)).toHaveText("I'm still __________ about moving.")
  await revealAnswer(page)
  await button(page, 'Hard').click()
  await expect(card(page)).toHaveCount(0)
  expect((await facts(page)).today).toMatchObject({ completions: 1, effort: 1 })
})

test('each step resumes with the same puzzle after leaving and reloading', async ({ page }) => {
  await publish(page, [fencePhrase])
  await page.goto('/')
  await start(page)
  const shown = async () => ({
    text: await front(page).or(answer(page)).innerText(),
    hint: await card(page).locator('.hint').allInnerTexts(),
  })
  const tab = (name: string) =>
    page.getByRole('navigation', { name: 'Pages' }).getByRole('button', { name })
  for (let step = 0; step < 3; step++) {
    await expect(card(page)).toBeVisible()
    const before = await shown()
    await tab('Settings').click()
    await expect(card(page)).toHaveCount(0)
    await tab('Practice').click()
    await start(page)
    await expect(card(page)).toBeVisible()
    expect(await shown()).toEqual(before)
    await page.reload()
    await start(page)
    await expect(card(page)).toBeVisible()
    expect(await shown()).toEqual(before)
    if (step < 2) await continueStep(page)
  }
  expect((await facts(page)).today.completions).toBe(0)
})

test('a Continue whose answer was lost is retried without skipping a step', async ({ page }) => {
  await publish(page, [fencePhrase])
  await page.goto('/')
  await start(page)
  let lost = 0
  await page.route('**/api/practice/complete', async (route) => {
    if (lost++) return route.continue()
    await route.fetch()
    await route.fulfill({ status: 503, json: { detail: 'Connection lost' } })
  })
  await button(page, 'Continue').click()
  await expect(answer(page).locator('mark')).toHaveText('on the fence')
  await button(page, 'Retry').click()
  await expect(button(page, 'Reveal')).toBeVisible()
  expect(easierFronts).toContain(await front(page).innerText())
  expect(lost).toBe(2)
})

const day = 24 * 3600 * 1000

async function moveBothClocks(page: Page, instant: Date) {
  await expect(await page.request.post(`/__test/clock/${instant.toISOString()}`)).toBeOK()
  await page.clock.setFixedTime(instant)
}

// The page only learns that it was away from the events a real browser sends.
async function setHidden(page: Page, hidden: boolean) {
  await page.evaluate((state) => {
    for (const [key, value] of Object.entries({
      hidden: state,
      visibilityState: state ? 'hidden' : 'visible',
    }))
      Object.defineProperty(document, key, { configurable: true, value })
    document.dispatchEvent(new Event('visibilitychange'))
    if (!state) window.dispatchEvent(new Event('focus'))
  }, hidden)
}

const shownCard = async (page: Page) =>
  (await (await page.request.get('/api/practice/current?language=en')).json()).card

// Works through the open session, missing every recall, and tells which kinds were rated.
// Only the page tells what is shown: the service moves on before the page draws the next card.
async function missEverything(page: Page) {
  const rated: string[] = []
  const example = answer(page).locator('mark')
  const entry = page.getByRole('button', { name: 'Start', exact: true })
  await expect(card(page)).toBeVisible()
  while (!(await entry.count())) {
    const studying = (await example.count()) > 0
    await revealAnswer(page)
    if (await button(page, 'Continue').count()) await button(page, 'Continue').click()
    else {
      const line = await page.getByTestId('mode-line').innerText()
      rated.push(line.endsWith('new') ? 'new' : 'recall')
      await button(page, 'Again').click()
    }
    // An example gives way to its own puzzle; a revealed card to a front, an example or the entry.
    await expect(studying ? front(page) : front(page).or(example).or(entry)).toBeVisible()
  }
  return rated.sort()
}

for (const left of ['the entry', 'a full example', 'an unsolved puzzle'] as const)
  test(`two weeks away with ${left} open leave exactly one due and two new`, async ({ page }) => {
    const began = new Date('2026-11-02T11:00:00Z')
    await moveBothClocks(page, began)
    await setSettings(page, { daily_due_limit: 1, daily_new_limit: 2 })
    await publish(page, numbered(6))
    await page.goto('/')
    await expect(offered(page)).toHaveText('0 due2 new')
    await start(page)
    expect(await missEverything(page)).toEqual(['new', 'new'])
    expect((await facts(page)).library).toMatchObject({ later_count: 2, new_count: 4 })
    if (left !== 'the entry') {
      await page.getByRole('button', { name: 'Extra', exact: true }).click()
      await expect(answer(page).locator('mark')).toBeVisible()
      if (left === 'an unsolved puzzle') await continueStep(page)
    }

    await setHidden(page, true)
    await moveBothClocks(page, new Date(began.getTime() + 14 * day))
    await setHidden(page, false)
    await expect(card(page)).toHaveCount(0)
    await expect(offered(page)).toHaveText('1 due2 new')
    expect((await facts(page)).library).toMatchObject({ due_count: 2, new_count: 4 })
    await start(page)
    expect(await missEverything(page)).toEqual(['new', 'new', 'recall'])
    expect((await facts(page)).today).toMatchObject({ completions: 3, new_attempts: 2, recalls: 1 })
  })

// Hiding the page interrupts a recording at once; a page behind another window keeps recording.
for (const hides of [false, true])
  test(`a recording left running overnight ${
    hides ? 'in the background' : 'behind another window'
  } is saved to its own sentence`, async ({ page }) => {
    const began = new Date('2026-11-02T11:00:00Z')
    await moveBothClocks(page, began)
    await publish(page, numbered(2))
    await page.goto('/')
    await start(page)
    await expect(card(page)).toBeVisible()
    const spoken = (await shownCard(page)).answer.text as string
    const other = spoken === 'Item 0 is here.' ? 'Item 1 is here.' : 'Item 0 is here.'
    await button(page, 'Record a take').click()
    await expect(button(page, 'Stop recording')).toBeVisible()
    expect(await savedTakes(page, spoken)).toEqual([])

    if (hides) await setHidden(page, true)
    await moveBothClocks(page, new Date(began.getTime() + day))
    if (hides) await setHidden(page, false)
    else await page.evaluate(() => window.dispatchEvent(new Event('focus')))
    await expect(card(page)).toHaveCount(0)
    await expect(offered(page)).toHaveText('0 due2 new')
    await expect.poll(async () => (await savedTakes(page, spoken)).length).toBe(1)
    const [take] = await savedTakes(page, spoken)
    expect(take).toMatchObject({ complete: !hides, stage: 'discover', answer: spoken })
    expect(take.byte_length).toBeGreaterThan(0)
    expect(await savedTakes(page, other)).toEqual([])
    expect((await facts(page)).work.completions).toBe(0)
  })

test('Library Practice left open overnight returns to the details of its phrase', async ({
  page,
}) => {
  const began = new Date('2026-11-02T11:00:00Z')
  await moveBothClocks(page, began)
  await publish(page, [fencePhrase])
  await page.goto('/#en/library')
  await libraryPhrase(page, fence).click()
  const practise = page.getByRole('main').getByRole('button', { name: 'Practice', exact: true })
  await practise.click()
  await expect(card(page)).toBeVisible()
  await setHidden(page, true)
  await moveBothClocks(page, new Date(began.getTime() + day))
  await setHidden(page, false)
  await expect(card(page)).toHaveCount(0)
  await expect(page.getByRole('group', { name: fence })).toBeVisible()
  await expect(practise).toBeVisible()
})

test('coming back on the same day leaves the open card alone', async ({ page }) => {
  const began = new Date('2026-11-02T11:00:00Z')
  await moveBothClocks(page, began)
  await publish(page, [fencePhrase])
  await page.goto('/')
  await start(page)
  await continueStep(page)
  const puzzle = await front(page).innerText()
  await setHidden(page, true)
  await moveBothClocks(page, new Date(began.getTime() + 6 * 3600 * 1000))
  await setHidden(page, false)
  await expect(front(page)).toHaveText(puzzle)
  await continueStep(page)
  await expect(front(page)).toHaveText("I'm still __________ about moving.")
})

test.describe('mobile', () => {
  test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true })

  test('Continue fits the phone dock beside Previous card and Skip', async ({ page }) => {
    await publish(page, [fencePhrase])
    await page.goto('/')
    await page.getByRole('button', { name: 'Start', exact: true }).tap()
    await expect(answer(page).locator('mark')).toBeVisible()
    for (const name of ['Previous card', 'Continue', 'Skip', 'Record a take'])
      await expect(button(page, name)).toBeInViewport({ ratio: 1 })
    const [previous, next, skip] = await Promise.all(
      ['Previous card', 'Continue', 'Skip'].map((name) => button(page, name).boundingBox()),
    )
    expect(previous!.x + previous!.width).toBeLessThanOrEqual(next!.x)
    expect(next!.x + next!.width).toBeLessThanOrEqual(skip!.x)
    expect(next!.height).toBeGreaterThanOrEqual(44)
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
    await button(page, 'Continue').tap()
    await button(page, 'Reveal').tap()
    await button(page, 'Continue').tap()
    await expect(front(page)).toHaveText("I'm still __________ about moving.")
  })
})
