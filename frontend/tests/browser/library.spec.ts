import type { Page } from '@playwright/test'
import { installFakeMedia } from './fake-media'
import { expect, test } from './fixtures'
import { openDetails } from './extra-package'
import { seedTake, startDaily } from './practice-api'
import {
  importPackage as importWith,
  journalTakes,
  publishPackage,
  libraryPhrase,
  playedMedia,
  phraseSearch,
  revealAnswer,
  type ExternalPackage,
  phraseItem,
} from './helpers'

test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true })

const phrase = (item_id: string, text: string, usage_contexts: string[], situation: string) => ({
  ...phraseItem(item_id, text, { situation }),
  detailed_explanation: `Longer help for ${text}`,
  usage_contexts,
})

function organizedPackage(packageId: string) {
  return {
    format: 'phrase-gym.package',
    version: 4,
    package_id: packageId,
    source_id: `${packageId}-source`,
    source_label: 'Mobile course',
    source_link: 'https://example.test/mobile',
    learning_language: 'en',
    meaning_language: 'en',
    lessons: [
      {
        lesson_id: 'small-talk',
        title: 'Small talk',
        phrases: [
          phrase(
            'so-far',
            'So far, so good.',
            ['small talk', 'progress update'],
            'Asked: How is it going?',
          ),
          phrase('nice', 'Nice to meet you.', ['greetings'], 'You are introduced to someone.'),
        ],
      },
      {
        lesson_id: 'meetings',
        title: 'Meetings',
        phrases: [
          phrase(
            'walk',
            'Could you walk me through that?',
            ['meetings'],
            'A process was too fast.',
          ),
          phrase('works', 'That works for me.', ['scheduling'], 'Accept the proposed time.'),
        ],
      },
    ],
  }
}

const importPackage = (page: Page, value: ExternalPackage, added: number) =>
  importWith(page, value, added, true)

async function noHorizontalScroll(page: Page) {
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
}

test.beforeEach(async ({ page }) => installFakeMedia(page))

test('mobile import, lesson choice, search, details and confirmed Delete', async ({ page }) => {
  await publishPackage(page, organizedPackage('mobile-library-v1'), 4)
  const active = (await startDaily(page)).card!
  await seedTake(page, active)
  const drawn = (await (await page.request.get(`/api/phrases/${active.phrase_id}`)).json()).target
  await page.goto('/')
  const card = page.locator('article.practice-card')
  const library = page.getByRole('region', { name: 'Library', exact: true })
  await expect(library).toHaveCount(0)
  await expect(phraseSearch(page)).toHaveCount(0)
  const counts = page.getByTestId('lesson-counts')
  await expect(counts).toHaveText('0 due · 4 new')
  const lesson = page.getByRole('combobox', { name: 'Lesson', exact: true })
  const options = page.getByRole('option')
  await expect(counts).toHaveText('0 due · 4 new')
  await expect(lesson).toHaveValue('')
  await expect(lesson).toHaveAttribute('placeholder', 'All lessons')
  await expect(page.getByText('Search lessons')).toHaveCount(0)
  await expect(options).toHaveCount(0)
  await lesson.tap()
  await expect(options).toHaveText([
    'All lessons',
    'Small talk · Mobile course',
    'Meetings · Mobile course',
  ])
  await lesson.fill('meet')
  await expect(options).toHaveText(['All lessons', 'Meetings · Mobile course'])
  await options.filter({ hasText: 'Meetings' }).tap()
  await expect(options).toHaveCount(0)
  await expect(lesson).toHaveValue('Meetings · Mobile course')
  await expect(lesson).not.toBeFocused()
  await expect(counts).toHaveText('0 due · 2 new')
  await noHorizontalScroll(page)
  await page.getByRole('navigation').getByRole('button', { name: 'Library', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Start', exact: true })).toHaveCount(0)
  const results = page.getByRole('list', { name: 'Phrases' })
  await expect(results.locator('strong')).toHaveText([
    'Could you walk me through that?',
    'That works for me.',
  ])
  await expect(library.getByRole('heading')).toHaveCount(0)
  await expect(results.getByRole('button')).toHaveCount(2)
  await expect(libraryPhrase(page, 'That works for me.')).toHaveAccessibleDescription(
    'Used for: scheduling Meetings',
  )
  await noHorizontalScroll(page)

  const find = phraseSearch(page)
  await find.fill('progress')
  await expect(page.getByText('Searching all lessons.')).toBeVisible()
  await expect(results.locator('strong')).toHaveText(['So far, so good.'])
  await expect(results).toContainText('Used for: small talk · progress update')
  await find.fill('zzz')
  await expect(page.getByText('Not in your Library yet.', { exact: true })).toBeVisible()

  await find.fill('how is it going')
  await libraryPhrase(page, 'So far, so good.').tap()
  const details = page.locator('.phrase-details')
  await expect(details.getByRole('heading', { name: 'So far, so good.' })).toBeVisible()
  await expect(details).toContainText('Used for: small talk · progress update')
  await expect(details).toContainText('Lesson: Small talk · Source: Mobile course')
  await expect(details).toContainText('New: not rated yet')
  await expect(details.getByText('Longer help for So far, so good.')).toHaveCount(0)
  await details.getByRole('button', { name: 'More explanation ▾', exact: true }).tap()
  await expect(details.getByText('Longer help for So far, so good.')).toBeVisible()
  await details.getByRole('button', { name: 'More explanation ▴' }).tap()
  await expect(details.getByText('Longer help for So far, so good.')).toHaveCount(0)
  await details.getByRole('button', { name: 'Ref' }).tap()
  await expect
    .poll(() => playedMedia(page))
    .toContainEqual(expect.stringMatching(/\/api\/sentences\/.+\/reference$/))
  await noHorizontalScroll(page)

  await details.getByRole('button', { name: '← Back' }).tap()
  await find.fill(drawn)
  await libraryPhrase(page, drawn).tap()
  await expect(details.getByRole('heading', { name: drawn })).toBeVisible()
  await expect(details.locator('.take')).toHaveCount(0)
  await details.getByRole('button', { name: 'Recording history' }).tap()
  await expect(details.locator('.take time')).toHaveText(/\d{4}-\d{2}-\d{2}/)
  await expect(details.getByRole('button', { name: 'Mine' })).toHaveCount(1)
  await details.getByRole('button', { name: '← Back' }).tap()
  await find.fill('how is it going')
  await libraryPhrase(page, 'So far, so good.').tap()
  await expect(details.getByRole('heading', { name: 'So far, so good.' })).toBeVisible()

  const phraseId = await page.evaluate(
    async () =>
      (await (await fetch('/api/phrases?language=en&query=so%20far')).json()).items[0].id as string,
  )
  await details.getByRole('button', { name: 'More actions' }).tap()
  await details.getByRole('button', { name: 'Delete phrase…' }).tap()
  const confirm = page.getByRole('dialog', { name: 'Delete “So far, so good.”?' })
  await expect(confirm).toContainText('its saved recordings will be permanently removed')
  await confirm.getByRole('button', { name: 'Cancel' }).tap()
  await expect(confirm).toBeHidden()
  await expect(details.getByRole('heading', { name: 'So far, so good.' })).toBeVisible()
  expect((await page.request.get(`/api/phrases/${phraseId}`)).status()).toBe(200)
  await details.getByRole('button', { name: 'More actions' }).tap()
  await details.getByRole('button', { name: 'Delete phrase…' }).tap()
  await confirm.getByRole('button', { name: 'Delete permanently' }).tap()
  await expect(page.getByText('Deleted “So far, so good.”.')).toBeVisible()
  expect((await page.request.get(`/api/phrases/${phraseId}`)).status()).toBe(404)
  await find.fill('so far')
  await expect(page.getByText('Not in your Library yet.', { exact: true })).toBeVisible()

  await find.fill('')
  await expect(lesson).toHaveValue('Meetings · Mobile course')
  await lesson.tap()
  await expect(lesson).toHaveValue('')
  await expect(lesson).toHaveAttribute('placeholder', 'Type to filter lessons')
  await options.filter({ hasText: 'Small talk' }).tap()
  await expect(lesson).toHaveValue('Small talk · Mobile course')
  await expect(results.locator('strong')).toHaveText(['Nice to meet you.'])
  await expect(counts).toHaveText('0 due · 1 new')
  await lesson.tap()
  await lesson.fill('meet')
  await expect(options).toHaveText(['All lessons', 'Meetings · Mobile course'])
  await expect(counts).toHaveText('0 due · 1 new')
  await lesson.fill('zzz')
  await expect(options).toHaveText(['All lessons'])
  await expect(page.locator('.combo-panel').getByText('No matches')).toBeVisible()
  await library.tap({ position: { x: 8, y: 8 } })
  await expect(options).toHaveCount(0)
  await expect(lesson).toHaveValue('Small talk · Mobile course')
  await expect(results.locator('strong')).toHaveText(['Nice to meet you.'])
  await expect(counts).toHaveText('0 due · 1 new')
  await libraryPhrase(page, 'Nice to meet you.').tap()
  await details.getByRole('button', { name: 'More actions' }).tap()
  await details.getByRole('button', { name: 'Delete phrase…' }).tap()
  await page
    .getByRole('dialog', { name: 'Delete “Nice to meet you.”?' })
    .getByRole('button', { name: 'Delete permanently' })
    .tap()
  await expect(
    page.getByRole('status').filter({ hasText: 'No phrases in this lesson' }),
  ).toBeVisible()
  await expect(counts).toHaveText('No phrases in this lesson')
  await page.getByRole('navigation').getByRole('button', { name: 'Practice', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Start', exact: true })).toBeDisabled()
  await expect(page.getByText('No phrases in this lesson.', { exact: true })).toBeVisible()

  await lesson.tap()
  await options.filter({ hasText: 'All lessons' }).tap()
  await expect(lesson).toHaveValue('')
  await expect(counts).toHaveText('0 due · 2 new')
  await page.getByRole('button', { name: 'Start', exact: true }).tap()
  await revealAnswer(page, true)
  await expect(card.getByTestId('practice-phrase')).toHaveText(
    /^(Could you walk me through that\?|That works for me\.)$/,
  )
  await expect(page.getByRole('alert')).toHaveCount(0)
})

test('a take pending for a deleted phrase stays recoverable until discarded', async ({ page }) => {
  await page.goto('/')
  const single = organizedPackage('mobile-pending-v1')
  single.lessons = [{ ...single.lessons[1], phrases: [single.lessons[1].phrases[1]] }]
  await importPackage(page, single, 1)
  await page.getByRole('button', { name: 'Start', exact: true }).tap()
  await page.route('**/api/recordings', (route) =>
    route.request().method() === 'POST'
      ? route.fulfill({ status: 503, json: { detail: 'Temporary save failure' } })
      : route.continue(),
  )
  const card = page.locator('article.practice-card')
  await card.getByRole('button', { name: 'Record a take' }).tap()
  await card.getByRole('button', { name: 'Stop recording' }).tap()
  await expect(page.getByRole('alert')).toContainText('1 recording could not be saved.')

  await page.getByRole('button', { name: 'Practice', exact: true }).tap()
  const waiting = page.getByTestId('pending-uploads')
  await expect(waiting).toHaveText('1 recording waiting to upload from this device')
  await openDetails(page, 'That works for me.', true)
  const details = page.locator('.phrase-details')
  await details.getByRole('button', { name: 'More actions' }).tap()
  await details.getByRole('button', { name: 'Delete phrase…' }).tap()
  await page.getByRole('button', { name: 'Delete permanently' }).tap()
  await expect(page.getByText('Deleted “That works for me.”.')).toBeVisible()
  await page.unroute('**/api/recordings')

  await page.getByRole('button', { name: 'Practice', exact: true }).tap()
  const refused = page.getByRole('alert').filter({ hasText: 'phrase was deleted' })
  await expect(refused).toContainText('A recording kept on this device cannot be saved')
  await expect(waiting).toHaveCount(0)
  await page.reload()
  await expect(refused).toBeVisible()
  await refused.getByRole('button', { name: 'Discard recording' }).tap()
  await expect(refused).toHaveCount(0)
  expect(await journalTakes(page)).toEqual([])
})

test('files left behind by a deletion stay visible after a restart until retry succeeds', async ({
  page,
}) => {
  const unfinished = {
    pending: 1,
    error:
      '1 file(s) of deleted phrases could not be removed yet: permission denied. ' +
      'Fix the problem, then retry cleanup.',
  }
  let statusReads = 0
  await page.route('**/api/cleanup', (route) => {
    statusReads++
    return route.fulfill({ json: unfinished })
  })
  await page.goto('/')
  await importPackage(page, organizedPackage('cleanup'), 4)
  expect(statusReads).toBe(0)
  await page.route('**/api/phrases/*', async (route) => {
    if (route.request().method() !== 'DELETE') return route.continue()
    const response = await route.fetch()
    await route.fulfill({ response, json: { ...(await response.json()), cleanup: unfinished } })
  })
  await openDetails(page, 'That works for me.', true)
  const details = page.locator('.phrase-details')
  await details.getByRole('button', { name: 'More actions' }).tap()
  await details.getByRole('button', { name: 'Delete phrase…' }).tap()
  await page.getByRole('button', { name: 'Delete permanently' }).tap()
  const notice = page.getByRole('alert').filter({ hasText: 'could not be removed yet' })
  await expect(notice).toContainText('permission denied')
  expect(statusReads).toBe(0)
  await page.reload()
  await expect(notice).toContainText('permission denied')
  expect(statusReads).toBe(1)
  await page.getByRole('button', { name: 'Retry cleanup' }).tap()
  await expect(notice).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Retry cleanup' })).toHaveCount(0)
  await page.reload()
  await expect(page.getByRole('button', { name: 'Sync', exact: true })).toBeEnabled()
  await expect(phraseSearch(page)).toBeVisible()
  expect(statusReads).toBe(1)
})

test('missing longer explanation disables expansion in the library and practice', async ({
  page,
}) => {
  const value = organizedPackage('no-longer-explanation')
  const first = value.lessons[0]!.phrases[0]!
  Reflect.deleteProperty(first, 'detailed_explanation')
  await page.goto('/')
  await importPackage(page, value, 4)
  await page.getByRole('navigation').getByRole('button', { name: 'Library', exact: true }).click()
  await libraryPhrase(page, first.target).click()
  const library = page.locator('.phrase-details')
  await expect(library.getByRole('button', { name: 'More explanation ▾' })).toBeDisabled()
  await expect(library.locator('.answer-help')).toContainText(first.explanation)
  await expect(library.locator('.answer-help')).toContainText(
    'Used for: small talk · progress update',
  )
  await library.getByRole('button', { name: 'Practice', exact: true }).click()
  const practice = page.locator('article.practice-card')
  await expect(practice.getByRole('button', { name: /explanation/ })).toHaveCount(0)
  await revealAnswer(page)
  await expect(practice.getByRole('button', { name: 'More explanation ▾' })).toBeDisabled()
  await expect(practice.locator('.answer-help')).toContainText(first.explanation)
  await expect(practice.locator('.answer-help')).toContainText(
    'Used for: small talk · progress update',
  )
  const audio = await practice.locator('.microphone').boundingBox()
  const description = await practice.locator('.answer-help').boundingBox()
  expect(description!.y).toBeGreaterThanOrEqual(audio!.y + audio!.height)
  await expect(practice).not.toContainText('No detailed explanation was prepared.')
  await expect(practice.locator('.explanation')).toHaveCount(0)
})
