import type { Page } from '@playwright/test'
import { installFakeMedia } from './fake-media'
import { expect, test } from './fixtures'
import { card, extraPackage, modeLine } from './extra-package'
import { importPackage, middayTomorrow, rateNew, revealAnswer, moveServerClock } from './helpers'

const status = (page: Page, text: string) => page.getByRole('status').filter({ hasText: text })

test.beforeEach(async ({ page }) => installFakeMedia(page))

test('daily limits are edited in Settings and govern Daily', async ({ page }) => {
  await page.goto('/')
  await importPackage(page, extraPackage, 3)
  await page.getByRole('button', { name: 'Settings', exact: true }).click()
  const due = page.getByLabel('Due phrases per day')
  const fresh = page.getByLabel('New phrases per day')
  const save = page.getByRole('button', { name: 'Save settings' })
  await expect(due).toHaveValue('20')
  await expect(fresh).toHaveValue('5')
  await due.fill('0')
  await fresh.fill('0')
  await save.click()
  await expect(status(page, 'cannot both be zero')).toBeVisible()
  await fresh.fill('2')
  await page.getByLabel('Learning timezone').fill('Europe/London')
  await save.click()
  await expect(status(page, 'Settings saved.')).toBeVisible()

  await page.getByRole('button', { name: 'Practice', exact: true }).click()
  await page.getByRole('button', { name: 'Start', exact: true }).click()
  await expect(modeLine(page)).toHaveText('1 / 2 new')
  await rateNew(page)
  await expect(modeLine(page)).toHaveText('2 / 2 new')
  await rateNew(page)
  await expect(page.getByText("Today's practice is complete.", { exact: true })).toBeVisible()

  await page.reload()
  await page.getByRole('button', { name: 'Settings', exact: true }).click()
  await expect(due).toHaveValue('0')
  await expect(fresh).toHaveValue('2')
  await expect(page.getByLabel('Learning timezone')).toHaveValue('Europe/London')
})

test('return pace choices show their return counts and set the rating forecasts', async ({
  page,
}) => {
  await page.goto('/')
  await importPackage(page, extraPackage, 3)
  await moveServerClock(page, middayTomorrow())
  await page.getByRole('button', { name: 'Settings', exact: true }).click()
  await expect(page.getByRole('radio', { name: /^Balanced/ })).toBeChecked()
  await expect(page.getByTestId('pace-often')).toHaveText(
    '5× first month · 9× first year · fewer slip',
  )
  await expect(page.getByTestId('pace-balanced')).toHaveText('3× first month · 7× first year')
  await expect(page.getByTestId('pace-rarely')).toHaveText(
    '2× first month · 4× first year · more slip',
  )
  await page.getByRole('radio', { name: /^Rarely/ }).check()
  await page.getByRole('button', { name: 'Save settings' }).click()
  await expect(status(page, 'Settings saved.')).toBeVisible()

  await page.reload()
  await page.getByRole('button', { name: 'Settings', exact: true }).click()
  await expect(page.getByRole('radio', { name: /^Rarely/ })).toBeChecked()
  await page.getByRole('button', { name: 'Practice', exact: true }).click()
  await page.getByRole('button', { name: 'Start', exact: true }).click()
  await revealAnswer(page)
  await expect(card(page).locator('.rating-return')).toHaveText(['1d', '1d', '2d', '8d'])
})

test('the Coach provider starts at Autodetect and a chosen one persists', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Settings', exact: true }).click()
  const provider = page.getByLabel('Coach provider')
  await expect(provider).toHaveValue('autodetect')
  await expect(provider.locator('option')).toHaveText([
    'Autodetect',
    'Codex subscription',
    'Claude subscription',
    'Gemini free',
  ])
  await provider.selectOption({ label: 'Claude subscription' })
  await page.getByRole('button', { name: 'Save settings' }).click()
  await expect(status(page, 'Settings saved.')).toBeVisible()

  await page.reload()
  await page.getByRole('button', { name: 'Settings', exact: true }).click()
  await expect(provider).toHaveValue('claude')
  const stored = await (await page.request.get('/api/settings')).json()
  expect(stored.coach_provider).toBe('claude')
})

test('the English reference voice defaults to Qwen and persists both choices', async ({ page }) => {
  await page.goto('/')
  const openSettings = () => page.getByRole('button', { name: 'Settings', exact: true }).click()
  const saveSettings = () => page.getByRole('button', { name: 'Save settings' }).click()
  await openSettings()
  const voice = page.getByLabel('English reference voice')
  await expect(voice).toHaveValue('auto')
  await expect(voice.locator('option')).toHaveText(['Qwen', 'Piper'])
  await voice.selectOption({ label: 'Piper' })
  await saveSettings()
  await expect(status(page, 'Settings saved.')).toBeVisible()

  await page.reload()
  await openSettings()
  await expect(voice).toHaveValue('piper')
  await voice.selectOption({ label: 'Qwen' })
  await saveSettings()
  await expect(status(page, 'Settings saved.')).toBeVisible()
  await page.reload()
  await openSettings()
  await expect(voice).toHaveValue('auto')
})

test.describe('mobile', () => {
  test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true })

  test('mobile Settings limits fit the screen', async ({ page }) => {
    await page.goto('/')
    await page.getByRole('button', { name: 'Settings', exact: true }).tap()
    await expect(page.getByLabel('New phrases per day')).toBeVisible()
    await expect(page.getByRole('radio', { name: /^Rarely/ })).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
  })
})
