import type { Page } from '@playwright/test'
import { card, details } from './extra-package'
import { installFakeMedia } from './fake-media'
import { expect, test } from './fixtures'
import {
  libraryPhrase,
  moveServerClock,
  phraseItem,
  phraseSearch,
  playedMedia,
  publishPackage,
  referenceUrl,
  savedTakes,
} from './helpers'
import { setSettings } from './practice-api'

const parcel = 'Please have the parcel ready by five at the latest.'
const noon = "You'll need to be out by noon at the latest."
const hidden = [{ text: 'at the latest' }]
const deadline = phraseItem('at-the-latest', parcel, {
  hidden,
  meaning: 'not after that time',
  hints: ['at / la...', 'a deadline'],
})
const twoSentences = {
  format: 'phrase-gym.package',
  version: 4,
  package_id: 'sentence-cards-v1',
  source_id: 'sentence-cards-source',
  source_label: 'Sentence course',
  learning_language: 'en',
  meaning_language: 'en',
  lessons: [
    {
      lesson_id: 'deadlines',
      title: 'Deadlines',
      phrases: [
        {
          ...deadline,
          target: 'at the latest',
          sentences: [
            deadline.sentences[0]!,
            {
              ...deadline.sentences[0]!,
              sentence_id: 's2',
              text: noon,
              meaning: 'no later than that',
              partner_line: 'When do we have to leave the flat?',
            },
          ],
        },
      ],
    },
  ],
}

const tab = (page: Page, name: string) =>
  page.getByRole('navigation', { name: 'Pages' }).getByRole('button', { name, exact: true })
const prompt = (page: Page) => card(page).locator('.practice-prompt')
const answer = (page: Page) => page.getByTestId('practice-phrase')

async function finishClip(page: Page) {
  await page.evaluate(() => {
    const media = (window as unknown as { __playedMedia: HTMLMediaElement[] }).__playedMedia.at(-1)!
    media.dispatchEvent(new Event('ended'))
  })
}

async function expectPlayed(page: Page, before: number, clips: (string | RegExp)[]) {
  for (let count = 1; count <= clips.length; count++) {
    await expect
      .poll(async () => (await playedMedia(page)).slice(before))
      .toEqual(
        clips
          .slice(0, count)
          .map((clip) =>
            typeof clip === 'string' ? expect.stringContaining(clip) : expect.stringMatching(clip),
          ),
      )
    await finishClip(page)
  }
}

async function recordTake(page: Page) {
  await card(page).getByRole('button', { name: 'Record a take' }).click()
  await card(page).getByRole('button', { name: 'Stop recording' }).click()
}

test.beforeEach(async ({ page }) => installFakeMedia(page))

for (const onReveal of [false, true])
  test(`each sentence keeps its own take and reference with Play reference on Reveal ${
    onReveal ? 'on' : 'off'
  }`, async ({ page }) => {
    await publishPackage(page, twoSentences, 1)
    await setSettings(page, { autoplay_reference_on_reveal: onReveal })
    let outage = true
    let firstTake = ''
    await page.route('**/api/recordings', async (route) => {
      const { id } = route.request().postDataJSON() as { id: string }
      firstTake ||= id
      if (outage && id === firstTake) return route.abort()
      await route.continue()
    })
    const blob = /^blob:/
    const parcelReference = await referenceUrl(page, parcel)
    const noonReference = await referenceUrl(page, noon)
    expect(noonReference).not.toBe(parcelReference)

    await page.goto('/')
    await expect(page.getByTestId('lesson-counts')).toHaveText('0 due · 1 new')
    await page.getByRole('button', { name: 'Start', exact: true }).click()
    await expect(prompt(page)).toHaveText('Please have the parcel ready by five __________.')
    let before = (await playedMedia(page)).length
    await recordTake(page)
    await expect(answer(page)).toHaveText(parcel)
    await expectPlayed(page, before, onReveal ? [blob] : [parcelReference, blob])
    await expect(card(page).getByRole('alert')).toContainText('1 recording could not be saved')
    await card(page).getByRole('button', { name: 'Hard', exact: true }).click()
    await expect(card(page)).toHaveCount(0)

    await tab(page, 'Library').click()
    await expect(page.getByRole('list', { name: 'Phrases' }).getByRole('listitem')).toHaveCount(1)
    await phraseSearch(page).fill('out by noon')
    await libraryPhrase(page, noon).click()
    await details(page).getByRole('button', { name: 'Practice', exact: true }).click()
    await expect(prompt(page)).toHaveText("You'll need to be out by noon __________.")
    await expect(card(page)).toContainText('When do we have to leave the flat?')
    before = (await playedMedia(page)).length
    if (onReveal) {
      await card(page).getByRole('button', { name: 'Reveal', exact: true }).click()
      await expectPlayed(page, before, [noonReference])
      before = (await playedMedia(page)).length
    }
    await recordTake(page)
    await expect(answer(page)).toHaveText(noon)
    await expectPlayed(page, before, onReveal ? [blob] : [noonReference, blob])
    await expect.poll(async () => (await savedTakes(page, noon)).length).toBe(1)
    expect(await savedTakes(page, parcel)).toEqual([])

    outage = false
    await page.reload()
    await expect.poll(async () => (await savedTakes(page, parcel)).length).toBe(1)
    const [parcelTake] = await savedTakes(page, parcel)
    const [noonTake, ...others] = await savedTakes(page, noon)
    expect(parcelTake.id).toBe(firstTake)
    expect(noonTake.id).not.toBe(firstTake)
    expect(others).toEqual([])

    await tab(page, 'Library').click()
    await libraryPhrase(page, parcel).click()
    for (const [text, reference, take] of [
      [parcel, parcelReference, parcelTake],
      [noon, noonReference, noonTake],
    ] as const) {
      const sentence = details(page).getByRole('group', { name: text })
      before = (await playedMedia(page)).length
      await sentence.getByRole('button', { name: 'Ref', exact: true }).click()
      await expectPlayed(page, before, [reference])
      await sentence.getByRole('button', { name: 'Recording history' }).click()
      await expect(sentence.getByRole('listitem')).toHaveCount(1)
      before = (await playedMedia(page)).length
      await sentence.getByRole('button', { name: 'Mine', exact: true }).click()
      await expectPlayed(page, before, [take.url])
    }
  })

test('the chosen sentence and its comparison survive a reload', async ({ page }) => {
  await publishPackage(page, twoSentences, 1)
  await page.goto('/')
  const start = page.getByRole('button', { name: 'Start', exact: true })
  for (const [text, front] of [
    [parcel, 'Please have the parcel ready by five __________.'],
    [noon, "You'll need to be out by noon __________."],
  ] as const) {
    await start.click()
    await expect(prompt(page)).toHaveText(front)
    await page.reload()
    await start.click()
    await expect(prompt(page)).toHaveText(front)
    await recordTake(page)
    await expectPlayed(page, 0, [/\/reference$/, /^blob:/])
    await expect.poll(async () => (await savedTakes(page, text)).length).toBe(1)

    await page.reload()
    await start.click()
    await expect(answer(page)).toHaveText(text)
    const [take] = await savedTakes(page, text)
    await card(page).getByRole('button', { name: 'Compare', exact: true }).click()
    await expectPlayed(page, 0, [await referenceUrl(page, text), take.url])
    await card(page).getByRole('button', { name: 'Hard', exact: true }).click()
    // The page stores today's counts once it shows them; moving the clock then drops them.
    await expect(page.getByTestId('lesson-counts')).toContainText('Nothing waiting today')
    await moveServerClock(page, new Date(Date.now() + 26 * 3600 * 1000).toISOString())
    await page.reload()
  }
})

test('a long sentence scrolls above the buttons in a low desktop window', async ({ page }) => {
  const text = `Please have the parcel ready ${'before the courier comes back '.repeat(12)}by five.`
  const value = structuredClone(twoSentences)
  const [phrase] = value.lessons[0]!.phrases
  phrase!.sentences = [{ ...phrase!.sentences[0]!, text, hidden: [{ text: 'by five' }] }]
  await publishPackage(page, value, 1, { unmet: true })
  await page.goto('/')
  await page.getByRole('button', { name: 'Start', exact: true }).click()
  const dock = page.locator('.rating-dock')
  const content = page.locator('.card-content')
  async function expectClear() {
    for (const height of [720, 600]) {
      await page.setViewportSize({ width: 1280, height })
      const [area, buttons] = [(await content.boundingBox())!, (await dock.boundingBox())!]
      const firstLine = await content.locator('h2').evaluate((heading) => {
        const words = document.createRange()
        words.selectNodeContents(heading)
        return words.getClientRects()[0]!.bottom
      })
      expect(area.y + area.height).toBeLessThanOrEqual(buttons.y)
      expect(firstLine).toBeLessThanOrEqual(area.y + area.height)
    }
  }
  await expect(dock.getByRole('button', { name: 'Continue' })).toBeVisible()
  await expectClear()
  await dock.getByRole('button', { name: 'Continue' }).click()
  await card(page).getByRole('button', { name: 'Reveal', exact: true }).click()
  await dock.getByRole('button', { name: 'Continue' }).click()
  await card(page).getByRole('button', { name: 'Reveal', exact: true }).click()
  await expect(dock.getByRole('button', { name: 'Good', exact: true })).toBeVisible()
  await expectClear()
})
