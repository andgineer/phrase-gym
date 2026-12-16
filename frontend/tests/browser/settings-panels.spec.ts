import type { Page } from '@playwright/test'
import { expect, test } from './fixtures'
import { reloadFresh, savingSettings, freshRequestId } from './helpers'

test.use({ coachEnabled: false })

const panelNames = ['Languages', 'Daily practice', 'Spaced repetition', 'Coach']
const panel = (page: Page, name: string) => page.getByRole('region', { name, exact: true })
const learning = (page: Page) =>
  panel(page, 'Languages').getByRole('group', { name: "I'm learning" })
// A row is found by its language name, since another row's help label can name the same language.
const row = (page: Page, name: string) =>
  learning(page)
    .getByRole('listitem')
    .filter({ has: page.locator('strong', { hasText: new RegExp(`^${name}$`) }) })
const tile = (page: Page, name: string) => page.locator('.pace-tile').filter({ hasText: name })
const pageOverflow = (page: Page) =>
  page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)

async function openSettings(page: Page) {
  await page.getByRole('navigation').getByRole('button', { name: 'Settings', exact: true }).click()
  await expect(panel(page, 'Coach')).toBeVisible()
}

test('Settings groups its choices into four labelled panels in order', async ({ page }) => {
  await page.goto('/')
  await openSettings(page)
  await expect(page.getByRole('region').locator('h2')).toHaveText(panelNames)
  for (const name of panelNames) await expect(panel(page, name)).toHaveClass(/card/)

  const languages = panel(page, 'Languages')
  await expect(languages.getByLabel('I speak')).toHaveValue('ru')
  await expect(learning(page).getByRole('listitem')).toHaveText([/English/, /German/])
  const picker = learning(page).getByRole('combobox', { name: 'Add language' })
  await expect(picker).toBeVisible()
  await expect(picker.locator('option').first()).toHaveText('Add a language…')
  await expect(learning(page).getByRole('list', { name: 'Learning languages' })).not.toContainText(
    'Add a language…',
  )

  const daily = panel(page, 'Daily practice')
  for (const label of [
    'Due phrases per day',
    'New phrases per day',
    'Learning timezone',
    'Practice days per week',
  ])
    await expect(daily.getByLabel(label)).toBeVisible()
  await expect(daily.getByRole('checkbox', { name: 'Play reference on Reveal' })).toBeVisible()
  await expect(panel(page, 'Coach').getByLabel('Coach provider')).toBeVisible()
  await expect(panel(page, 'Coach').getByLabel('English reference voice')).toBeVisible()
})

test('the native language chosen under I speak names each row’s help choice', async ({ page }) => {
  await page.goto('/')
  await openSettings(page)
  await expect(panel(page, 'Languages')).toContainText(
    'Hidden languages leave the language buttons but keep their phrases. Only a language with no phrases and nothing waiting in Coach can be deleted.',
  )
  await savingSettings(page, () =>
    panel(page, 'Languages').getByLabel('I speak').selectOption({ label: 'English' }),
  )
  expect((await (await page.request.get('/api/settings')).json()).native_language).toBe('en')
  await expect(row(page, 'English').getByRole('checkbox')).toHaveCount(0)
  const germanHelp = row(page, 'German').getByRole('checkbox', { name: 'Help in English' })
  await expect(germanHelp).toBeChecked()
  await savingSettings(page, () => germanHelp.uncheck())
  await page.reload()
  await expect(panel(page, 'Languages').getByLabel('I speak')).toHaveValue('en')
  await expect(germanHelp).not.toBeChecked()
  const stored = await (await page.request.get('/api/settings')).json()
  expect(stored).toMatchObject({ native_language: 'en', translation: { de: false } })
})

test('a hidden language is labelled Hidden in its row', async ({ page }) => {
  await page.goto('/')
  // A request waiting in Coach keeps the hidden language listed.
  const waiting = await page.request.post('/api/coach/requests', {
    data: {
      request_id: freshRequestId(),
      text: 'Tisch',
      learning_language: 'de',
      destination: { kind: 'new', name: 'Alltag' },
    },
  })
  expect(waiting.ok()).toBe(true)
  await page.request.post('/api/languages/de/hide')
  await reloadFresh(page, '/#en/settings')
  await expect(row(page, 'German').locator('.language-hidden')).toHaveText('Hidden')
  await expect(row(page, 'English')).not.toContainText('Hidden')
  await row(page, 'German').getByRole('button', { name: 'Show' }).click()
  await expect(row(page, 'German')).not.toContainText('Hidden')
})

test('the chosen return pace tile stands out and another choice saves', async ({ page }) => {
  await page.goto('/')
  await openSettings(page)
  const pace = panel(page, 'Spaced repetition')
  await expect(pace.locator('.pace-tile')).toHaveCount(3)
  await expect(tile(page, 'Balanced')).toHaveClass(/selected/)
  await expect(tile(page, 'Balanced').getByRole('radio')).toBeChecked()
  await expect(tile(page, 'Often')).not.toHaveClass(/selected/)
  const border = (name: string) =>
    tile(page, name).evaluate((element) => getComputedStyle(element).borderColor)
  expect(await border('Balanced')).not.toBe(await border('Often'))

  await savingSettings(page, () => tile(page, 'Often').click())
  await expect(tile(page, 'Often')).toHaveClass(/selected/)
  await expect(tile(page, 'Balanced')).not.toHaveClass(/selected/)
  const stored = await (await page.request.get('/api/settings')).json()
  expect(stored.return_pace).toBe('often')
})

test.describe('on a phone', () => {
  test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true })

  test('the panels stack in one column without sideways scrolling', async ({ page }) => {
    await page.goto('/#en/settings')
    await expect(panel(page, 'Coach')).toBeVisible()
    const lefts = await page
      .getByRole('region')
      .evaluateAll((panels) => panels.map((element) => element.getBoundingClientRect().left))
    expect(new Set(lefts).size).toBe(1)
    const tiles = await page
      .locator('.pace-tile')
      .evaluateAll((items) => items.map((element) => element.getBoundingClientRect().left))
    expect(new Set(tiles).size).toBe(1)
    expect(await pageOverflow(page)).toBeLessThanOrEqual(0)
  })
})
