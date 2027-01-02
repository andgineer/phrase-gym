import type { Page } from '@playwright/test'
import { installFakeMedia } from '../browser/fake-media'
import { expect, test as base } from '../browser/fixtures'
import { continueStep, libraryPhrase, moveServerClock, publishPackage } from '../browser/helpers'
import { silencePlayback } from '../browser/silent-playback'

const test = base.extend({
  context: async ({ browser }, use) => {
    const context = await browser.newContext({
      viewport: { width: 390, height: 770 },
      deviceScaleFactor: 2,
      hasTouch: true,
      isMobile: true,
    })
    await silencePlayback(context)
    await use(context)
    await context.close()
  },
})
test.use({ coachEnabled: false })

const sentence = (id: string, text: string, target: string, meaning: string, partner: string) => ({
  sentence_id: id,
  text,
  hidden: [{ text: target }],
  meaning,
  partner_line: partner,
  hints: ['p… i… b… e…'],
  easier: [{ hidden: [{ text: 'by ear' }], hints: ['how a pianist works without sheet music'] }],
})
const later = "I may work late. Let's play it by ear."
const lesson = {
  format: 'phrase-gym.package',
  version: 4,
  package_id: 'sample-weekend-plans-v1',
  source_id: 'sample-weekend-plans',
  source_label: 'Sample lesson',
  learning_language: 'en',
  meaning_language: 'en',
  lessons: [
    {
      lesson_id: 'weekend-plans',
      title: 'Weekend plans',
      phrases: [
        {
          item_id: 'by-ear',
          target: 'play it by ear',
          explanation: '**Play it by ear** means to decide as things happen, without a fixed plan.',
          detailed_explanation: 'Буквально — «играть на слух»: решать по ходу дела, без плана.',
          usage_contexts: ['making plans', 'travel'],
          sentences: [
            sentence(
              's1',
              "Let's play it by ear on Sunday.",
              'play it by ear',
              'decide later, as things happen',
              'Beach or museum this weekend?',
            ),
            sentence(
              's2',
              later,
              'play it by ear',
              'decide when we know more',
              'What time shall we meet tonight?',
            ),
            sentence(
              's3',
              'We never book anything. We play it by ear.',
              'play it by ear',
              'make decisions along the way',
              'How do you plan your trips?',
            ),
          ],
        },
      ],
    },
  ],
}

const images = new URL('../../../docs/common/images/', import.meta.url).pathname
const shoot = async (page: Page, name: string) => {
  await page.evaluate(() => (document.activeElement as HTMLElement | null)?.blur())
  await page.screenshot({ path: `${images}${name}.png` })
}

test('the pictures of the learner guide', async ({ page }) => {
  const button = (name: string) =>
    page.locator('article.practice-card').getByRole('button', { name, exact: true })
  const answer = page.getByTestId('practice-phrase')
  await installFakeMedia(page)
  const start = () => page.getByRole('button', { name: 'Start', exact: true }).click()
  await publishPackage(page, lesson, 1, { unmet: true })
  await page.goto('/')

  await page.getByRole('navigation').getByRole('button', { name: 'Library' }).click()
  await libraryPhrase(page, lesson.lessons[0]!.phrases[0]!.sentences[0]!.text).click()
  await expect(page.getByRole('heading', { name: 'play it by ear' })).toBeVisible()
  await shoot(page, 'library-phrase')

  await page.getByRole('navigation').getByRole('button', { name: 'Practice' }).click()
  await start()
  await expect(answer).toContainText('on Sunday')
  await shoot(page, 'practice-example')
  await continueStep(page)
  await expect(button('Reveal')).toBeVisible()
  await shoot(page, 'practice-puzzle')
  await continueStep(page)
  await button('Reveal').click()
  await button('Good').click()

  for (let day = 1; ; day++) {
    expect(day).toBeLessThan(60)
    const at = new Date(Date.now() + day * 24 * 3600 * 1000)
    at.setUTCHours(11, 0, 0, 0)
    await moveServerClock(page, at.toISOString())
    await page.goto('/')
    await page.reload()
    const open = page.getByRole('button', { name: 'Start', exact: true })
    await expect(open).toBeVisible()
    await expect(page.locator('.session-entry')).toContainText(/due|Next|next|new/)
    if (await open.isDisabled()) continue
    await open.click()
    await expect(button('Reveal')).toBeVisible()
    const front = await page.locator('.practice-prompt').innerText()
    if (front.startsWith('I may work late') && day > 5) break
    await button('Reveal').click()
    await button('Good').click()
    await expect(answer).toHaveCount(0)
  }
  await shoot(page, 'practice-cue')
  await button('Record a take').click()
  await button('Stop recording').click()
  await expect(answer).toHaveText(later)
  // Ends the automatic comparison of the reference and the take.
  for (let clip = 1; clip <= 2; clip++) {
    await expect
      .poll(() =>
        page.evaluate(() => (window as never as { __playedUrls: string[] }).__playedUrls?.length),
      )
      .toBe(clip)
    await page.evaluate(() =>
      (window as never as { __playedMedia: HTMLMediaElement[] }).__playedMedia
        .at(-1)!
        .dispatchEvent(new Event('ended')),
    )
  }
  await expect(button('Record a take')).toBeVisible()
  await shoot(page, 'practice-compare')
})
