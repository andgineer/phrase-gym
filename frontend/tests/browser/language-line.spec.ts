import type { Page } from '@playwright/test'
import { expect, test } from './fixtures'
import { extraPackage, texts as englishTexts } from './extra-package'
import {
  publishPackage,
  reloadFresh,
  revealAnswer,
  savingSettings,
  freshRequestId,
  phraseItem,
} from './helpers'

test.use({ coachEnabled: false })

const germanTexts = ['Guten Morgen!', 'Wie geht’s?']
const germanPackage = {
  format: 'phrase-gym.package',
  version: 4,
  package_id: 'deutsch-line-v1',
  source_id: 'deutsch-line',
  source_label: 'Deutschkurs',
  learning_language: 'de',
  meaning_language: 'ru',
  lessons: [
    {
      lesson_id: 'gruesse',
      title: 'Grüße',
      phrases: germanTexts.map((text, index) => ({
        ...phraseItem(`gruss-${index}`, text, {
          meaning: `Значение номер ${index + 1}`,
          hints: [`hinweis ${index}`, `tipp ${index}`],
        }),
        explanation: `Перевод: ${text}`,
        usage_contexts: ['Alltag'],
      })),
    },
  ],
}

const line = (page: Page) => page.getByRole('navigation', { name: 'Learning language' })
const languageButton = (page: Page, name: string) => line(page).getByRole('button', { name })
const tab = (page: Page, name: string) =>
  page.getByRole('navigation', { name: 'Pages' }).getByRole('button', { name, exact: true })
const languages = (page: Page) => page.getByRole('region', { name: 'Languages' })
const row = (page: Page, name: string) =>
  languages(page).getByRole('listitem').filter({ hasText: name })
const hash = (page: Page) => page.evaluate(() => window.location.hash)
const counts = (page: Page) => page.locator('.waiting-counts')
const libraryTexts = (page: Page) =>
  page.getByRole('list', { name: 'Phrases' }).locator('strong[id^="phrase-result-"]')
const shown = async (page: Page) => (await (await page.request.get('/api/languages')).json()).shown

const addLanguage = (page: Page, name: string) =>
  languages(page).getByRole('combobox', { name: 'Add language' }).selectOption({ label: name })

async function manage(page: Page, name: string, action: 'Hide' | 'Show' | 'Delete…') {
  await tab(page, 'Settings').click()
  await row(page, name).getByRole('button', { name: action }).click()
}

test('the line sits above the language tabs and switches the language in place', async ({
  page,
}) => {
  await page.goto('/')
  await publishPackage(page, extraPackage, englishTexts.length)
  await publishPackage(page, germanPackage, germanTexts.length)
  await reloadFresh(page, '/#en')
  const history = await page.evaluate(() => window.history.length)
  for (const [name, address] of [
    ['Library', 'library'],
    ['Coach', 'coach'],
  ] as const) {
    await tab(page, name).click()
    await expect(languageButton(page, 'English')).toHaveAttribute('aria-current', 'true')
    await languageButton(page, 'German').click()
    await expect(languageButton(page, 'German')).toHaveAttribute('aria-current', 'true')
    await expect(languageButton(page, 'English')).not.toHaveAttribute('aria-current')
    await expect(tab(page, name)).toHaveAttribute('aria-current', 'page')
    expect(await hash(page)).toBe(`#de/${address}`)
    await languageButton(page, 'English').click()
    expect(await hash(page)).toBe(`#en/${address}`)
  }
  await tab(page, 'Library').click()
  await languageButton(page, 'German').click()
  await expect(libraryTexts(page)).toHaveText(germanTexts)
  expect(await page.evaluate(() => window.history.length)).toBe(history)

  // Settings apply to every language, so the line is absent there and the language stays.
  await tab(page, 'Settings').click()
  await expect(languages(page)).toBeVisible()
  await expect(line(page)).toHaveCount(0)
  expect(await hash(page)).toBe('#de/settings')
  await tab(page, 'Library').click()
  await expect(languageButton(page, 'German')).toHaveAttribute('aria-current', 'true')
  await expect(libraryTexts(page)).toHaveText(germanTexts)

  // Leaving an open card through the line behaves like leaving it through a tab.
  await tab(page, 'Practice').click()
  await languageButton(page, 'English').click()
  await page.getByRole('button', { name: 'Start', exact: true }).click()
  await revealAnswer(page)
  const answer = (await page.getByTestId('practice-phrase').textContent())?.trim()
  await expect(languageButton(page, 'English')).toHaveAttribute('aria-current', 'true')
  await languageButton(page, 'German').click()
  await expect(page.getByTestId('practice-phrase')).toHaveCount(0)
  await expect(tab(page, 'Practice')).toHaveAttribute('aria-current', 'page')
  await expect(counts(page)).toContainText(`${germanTexts.length} new`)
  expect(await hash(page)).toBe('#de')
  await languageButton(page, 'English').click()
  await page.getByRole('button', { name: 'Start', exact: true }).click()
  await expect(page.getByTestId('practice-phrase')).toHaveText(answer!)
})

test('hiding keeps a language’s phrases and adding it back restores them', async ({ page }) => {
  await page.goto('/')
  await publishPackage(page, germanPackage, germanTexts.length)
  await reloadFresh(page, '/#de/library')
  await expect(libraryTexts(page)).toHaveText(germanTexts)

  await manage(page, 'German', 'Hide')
  await expect(row(page, 'German').getByRole('button', { name: 'Show' })).toBeVisible()
  await expect(tab(page, 'Settings')).toHaveAttribute('aria-current', 'page')
  expect(await hash(page)).toBe('#en/settings')
  expect(await shown(page)).toEqual(['en'])
  await tab(page, 'Library').click()
  await expect(languageButton(page, 'German')).toHaveCount(0)
  await expect(languageButton(page, 'English')).toHaveAttribute('aria-current', 'true')
  expect(await hash(page)).toBe('#en/library')

  await tab(page, 'Settings').click()
  await expect(row(page, 'English').getByRole('button', { name: 'Hide' })).toBeDisabled()
  await expect(row(page, 'English').getByRole('button', { name: 'Delete…' })).toBeDisabled()
  await expect(row(page, 'German')).toContainText(`${germanTexts.length} phrases`)
  await row(page, 'German').getByRole('button', { name: 'Show' }).click()
  await expect(row(page, 'German').getByRole('button', { name: 'Hide' })).toBeEnabled()
  await tab(page, 'Library').click()
  await expect(line(page).getByRole('button')).toHaveText(['English', 'German'])
  await languageButton(page, 'German').click()
  await expect(libraryTexts(page)).toHaveText(germanTexts)
})

test('an empty language can be deleted and one with phrases or waiting requests cannot', async ({
  page,
}) => {
  await page.goto('/')
  await publishPackage(page, extraPackage, englishTexts.length)
  const lesson = await page.request.post('/api/coach/requests', {
    data: {
      request_id: freshRequestId(),
      text: 'Tisch',
      learning_language: 'de',
      destination: { kind: 'new', name: 'Leere Lektion' },
    },
  })
  expect(lesson.ok()).toBe(true)
  await reloadFresh(page, '/#de/settings')
  const destinations = () => page.request.get('/api/lessons/destinations?language=de')
  expect(await (await destinations()).json()).toHaveLength(1)

  // A request still waiting in Coach would lose its lesson, so it blocks deletion.
  await expect(row(page, 'German')).toContainText('No phrases · 1 waiting in Coach')
  await expect(row(page, 'German').getByRole('button', { name: 'Delete…' })).toBeDisabled()
  await tab(page, 'Coach').click()
  const work = await (await page.request.post('/api/imports/coach/next')).json()
  const failed = await page.request.post(`/api/imports/${work.package_id}/failure`, {
    data: { error: 'Test finished', retry_helps: true },
  })
  expect(failed.ok()).toBe(true)

  await manage(page, 'German', 'Delete…')
  const confirm = languages(page).getByRole('group', { name: 'Confirm deletion' })
  await expect(confirm).toContainText('Delete German?')
  await confirm.getByRole('button', { name: 'Delete permanently' }).click()
  await expect(confirm).toHaveCount(0)
  // A deleted language leaves the list and returns to the languages that can be added.
  await expect(row(page, 'German')).toHaveCount(0)
  expect(await hash(page)).toBe('#en/settings')
  expect(await (await destinations()).json()).toEqual([])
  await tab(page, 'Coach').click()
  await expect(languageButton(page, 'German')).toHaveCount(0)

  await tab(page, 'Settings').click()
  await addLanguage(page, 'German')
  await expect(row(page, 'German')).toContainText('No phrases')
  // Phrases that arrive while Settings is open are refused at deletion.
  await publishPackage(page, germanPackage, germanTexts.length)
  await row(page, 'German').getByRole('button', { name: 'Delete…' }).click()
  await languages(page).getByRole('button', { name: 'Delete permanently' }).click()
  await expect(languages(page).getByRole('alert')).toHaveText(
    'German has 2 phrases. Hide it to keep them, or delete its phrases first.',
  )
  await expect(row(page, 'German')).toContainText('2 phrases')
  await expect(row(page, 'German').getByRole('button', { name: 'Delete…' })).toBeDisabled()
  await tab(page, 'Coach').click()
  await expect(line(page).getByRole('button')).toHaveText(['English', 'German'])
  await languageButton(page, 'German').click()
  await tab(page, 'Library').click()
  await expect(libraryTexts(page)).toHaveText(germanTexts)
})

test('an address naming no shown language opens the first shown one', async ({ page }) => {
  await page.goto('/')
  await publishPackage(page, germanPackage, germanTexts.length)
  for (const language of ['en', 'de']) await page.request.post(`/api/languages/${language}/hide`)
  await page.request.post('/api/languages/en/show')
  expect(await shown(page)).toEqual(['de', 'en'])
  await reloadFresh(page, '/')
  await expect(languageButton(page, 'German')).toHaveAttribute('aria-current', 'true')
  await expect(counts(page)).toContainText(`${germanTexts.length} new`)
  expect(await hash(page)).toBe('#de')
  await page.goto('/#library')
  await expect(tab(page, 'Library')).toHaveAttribute('aria-current', 'page')
  await expect(libraryTexts(page)).toHaveText(germanTexts)
  expect(await hash(page)).toBe('#de/library')

  await page.request.post('/api/languages/en/hide')
  await page.goto('/#en/library')
  await reloadFresh(page)
  await expect(tab(page, 'Practice')).toHaveAttribute('aria-current', 'page')
  await expect(line(page).getByRole('button')).toHaveText(['German'])
  await expect(languageButton(page, 'German')).toHaveAttribute('aria-current', 'true')
  expect(await hash(page)).toBe('#de')
  await page.goto('/#settings')
  await reloadFresh(page)
  await expect(tab(page, 'Settings')).toHaveAttribute('aria-current', 'page')
  expect(await hash(page)).toBe('#de/settings')
})

test('a language from the catalog is added in Settings and keeps its own help choice', async ({
  page,
}) => {
  await reloadFresh(page, '/#en/settings')
  const picker = languages(page).getByRole('combobox', { name: 'Add language' })
  await expect(picker.locator('option', { hasText: 'Serbian' })).toHaveCount(1)
  await expect(picker.locator('option', { hasText: 'German' })).toHaveCount(0)
  await addLanguage(page, 'Serbian')
  await expect(row(page, 'Serbian')).toContainText('No phrases')
  await expect(picker).toHaveValue('')
  await expect(picker.locator('option', { hasText: 'Serbian' })).toHaveCount(0)
  expect(await shown(page)).toEqual(['en', 'de', 'sr'])

  const help = (name: string) => row(page, name).getByRole('checkbox', { name: 'Help in Russian' })
  await expect(help('English')).not.toBeChecked()
  await expect(help('Serbian')).not.toBeChecked()
  await savingSettings(page, () => help('Serbian').check())
  await page.reload()
  await expect(help('Serbian')).toBeChecked()
  await expect(help('German')).toBeChecked()

  await tab(page, 'Coach').click()
  await expect(line(page).getByRole('button')).toHaveText(['English', 'German', 'Serbian'])
  await languageButton(page, 'Serbian').click()
  expect(await hash(page)).toBe('#sr/coach')
})

test.describe('on a phone', () => {
  test.use({ viewport: { width: 375, height: 812 }, hasTouch: true, isMobile: true })

  const names = ['English', 'German', 'Serbian', 'Spanish', 'Italian', 'Croatian']
  // Install the fixture before startup can cache the server's default two languages.
  async function serveLine(page: Page, count: number) {
    const languages = names.map((name, index) => ({
      language: index < 2 ? ['en', 'de'][index] : name.slice(0, 2).toLowerCase(),
      name,
      phrase_count: 0,
      waiting_requests: 0,
    }))
    await page.unroute('**/api/languages')
    await page.route('**/api/languages', (route) =>
      route.fulfill({
        json: {
          shown: languages.slice(0, count).map((item) => item.language),
          languages,
          catalog: languages.map(({ language, name }) => ({ language, name })),
        },
      }),
    )
    if (page.url() === 'about:blank') await page.goto('/#en')
    else await reloadFresh(page)
    await expect(line(page).getByRole('button')).toHaveText(names.slice(0, count))
  }
  const overflow = (page: Page) =>
    line(page).evaluate((element) => element.scrollWidth - element.clientWidth)
  const pageOverflow = (page: Page) =>
    page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)

  test('four languages fit and more scroll sideways', async ({ page }) => {
    await serveLine(page, 4)
    expect(await overflow(page)).toBeLessThanOrEqual(0)
    expect(await pageOverflow(page)).toBeLessThanOrEqual(0)

    await serveLine(page, 6)
    expect(await overflow(page)).toBeGreaterThan(0)
    expect(await pageOverflow(page)).toBeLessThanOrEqual(0)
    await expect(languageButton(page, 'Croatian')).not.toBeInViewport({ ratio: 1 })
    await line(page).evaluate((element) => (element.scrollLeft = element.scrollWidth))
    await expect(languageButton(page, 'Croatian')).toBeInViewport({ ratio: 1 })
    await expect(languageButton(page, 'English')).not.toBeInViewport({ ratio: 1 })
  })
})

test('choosing another lesson for a hidden language’s Coach result shows it again', async ({
  page,
}) => {
  await page.goto('/')
  const submitted = await page.request.post('/api/coach/requests', {
    data: {
      request_id: freshRequestId(),
      text: 'Tisch',
      learning_language: 'de',
      destination: { kind: 'new', name: 'Weg' },
    },
  })
  const { lesson_id, request_id: requestId } = await submitted.json()
  const deleted = await page.request.delete(`/api/lessons/${lesson_id}`)
  expect(deleted.ok()).toBe(true)
  expect(await (await page.request.post('/api/imports/coach/next')).json()).toBeNull()
  await page.request.post('/api/languages/de/hide')

  await reloadFresh(page, '/#en/coach')
  await expect(line(page).getByRole('button')).toHaveText(['English'])
  await page.getByRole('button', { name: 'Choose another lesson…' }).click()
  await expect(line(page).getByRole('button')).toHaveText(['English', 'German'])
  await expect(languageButton(page, 'German')).toHaveAttribute('aria-current', 'true')
  await expect(page.getByRole('textbox', { name: 'Phrase or word for Coach' })).toHaveValue('Tisch')
  expect(await hash(page)).toBe('#de/coach')
  expect(await shown(page)).toEqual(['en', 'de'])

  // Sending the unchanged text to a new lesson replaces the failed request in the inbox.
  await page.getByRole('textbox', { name: 'Lesson name', exact: true }).fill('Neu')
  const requested = page.waitForRequest('**/api/coach/requests')
  await page.getByRole('button', { name: 'Send', exact: true }).click()
  const replaced = (await requested).postDataJSON()
  expect(replaced.replaces).toBe(requestId)
  expect(replaced.request_id).not.toBe(requestId)
  await expect(page.getByRole('status').filter({ hasText: 'Saved for Coach.' })).toBeVisible()
  await expect(page.getByRole('list', { name: 'Coach results' })).toHaveCount(0)
})
