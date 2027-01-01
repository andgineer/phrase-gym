import type { Page } from '@playwright/test'
import { installFakeMedia } from './fake-media'
import { expect, test } from './fixtures'
import { card, extraPackage, modeLine } from './extra-package'
import {
  importPackage,
  middayTomorrow,
  rateNew,
  revealAnswer,
  moveServerClock,
  savingSettings,
} from './helpers'

const storedSettings = async (page: Page) => (await page.request.get('/api/settings')).json()
const status = (page: Page, text: string) => page.getByRole('status').filter({ hasText: text })

test.beforeEach(async ({ page }) => installFakeMedia(page))

test('daily limits are edited in Settings and govern Daily', async ({ page }) => {
  await page.goto('/')
  await importPackage(page, extraPackage, 3)
  await page.getByRole('button', { name: 'Settings', exact: true }).click()
  const due = page.getByLabel('Due phrases per day')
  const fresh = page.getByLabel('New phrases per day')
  await expect(due).toHaveValue('20')
  await expect(fresh).toHaveValue('5')
  await expect(page.getByRole('button', { name: /save/i })).toHaveCount(0)
  await savingSettings(page, async () => {
    await due.fill('0')
    await due.blur()
  })
  await fresh.fill('0')
  await fresh.blur()
  await expect(status(page, 'cannot both be zero')).toBeVisible()
  await savingSettings(page, async () => {
    await fresh.fill('2')
    await fresh.blur()
  })
  await expect(status(page, 'Settings saved.')).toBeVisible()
  const timezone = page.getByLabel('Learning timezone')
  await savingSettings(page, async () => {
    await timezone.fill('Europe/London')
    await timezone.blur()
  })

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
  await savingSettings(page, () => page.getByRole('radio', { name: /^Rarely/ }).check())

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
  await savingSettings(page, () => provider.selectOption({ label: 'Claude subscription' }))

  await page.reload()
  await page.getByRole('button', { name: 'Settings', exact: true }).click()
  await expect(provider).toHaveValue('claude')
  expect((await storedSettings(page)).coach_provider).toBe('claude')
})

test('the English reference voice defaults to Qwen and persists both choices', async ({ page }) => {
  await page.goto('/')
  const openSettings = () => page.getByRole('button', { name: 'Settings', exact: true }).click()
  await openSettings()
  const voice = page.getByLabel('English reference voice')
  await expect(voice).toHaveValue('auto')
  await expect(voice.locator('option')).toHaveText(['Qwen', 'Piper'])
  await expect(page.getByText(/failures require Retry/)).toBeVisible()
  await expect(page.getByText(/Other languages choose automatically/)).toBeVisible()
  await savingSettings(page, () => voice.selectOption({ label: 'Piper' }))

  await page.reload()
  await openSettings()
  await expect(voice).toHaveValue('piper')
  await savingSettings(page, () => voice.selectOption({ label: 'Qwen' }))
  await page.reload()
  await openSettings()
  await expect(voice).toHaveValue('auto')
})

test('a choice switched back while it is being saved ends as chosen last', async ({ page }) => {
  await page.goto('/#en/settings')
  const autoplay = page.getByRole('checkbox', { name: 'Play reference on Reveal' })
  const sent: boolean[] = []
  let answer!: () => void
  const held = new Promise<void>((resolve) => (answer = resolve))
  await page.route('**/api/settings', async (route) => {
    if (route.request().method() === 'GET') return route.continue()
    sent.push(route.request().postDataJSON().autoplay_reference_on_reveal)
    await held
    await route.continue()
  })
  await autoplay.check()
  await expect.poll(() => sent).toEqual([true])
  await autoplay.uncheck()
  answer()
  await expect.poll(() => sent).toEqual([true, false])
  await expect
    .poll(async () => (await storedSettings(page)).autoplay_reference_on_reveal)
    .toBe(false)
  await expect(autoplay).not.toBeChecked()
})

test('two open editors holding the same settings keep each other’s changes', async ({
  page,
  context,
}) => {
  const other = await context.newPage()
  for (const editor of [page, other]) {
    await editor.goto('/#en/settings')
    await expect(editor.getByLabel('Due phrases per day')).toHaveValue('20')
  }
  const help = (editor: Page, language: string) =>
    editor
      .getByRole('list', { name: 'Learning languages' })
      .getByRole('listitem')
      .filter({ hasText: language })
      .getByRole('checkbox', { name: 'Help in Russian' })
  const limit = async (editor: Page, label: string, value: string) => {
    await editor.getByLabel(label).fill(value)
    await editor.getByLabel(label).blur()
  }
  await savingSettings(page, () => limit(page, 'Due phrases per day', '10'))
  await savingSettings(other, () => limit(other, 'New phrases per day', '3'))
  await savingSettings(page, () => help(page, 'English').check())
  await savingSettings(other, () => help(other, 'German').uncheck())
  expect(await storedSettings(page)).toMatchObject({
    daily_due_limit: 10,
    daily_new_limit: 3,
    translation: { en: true, de: false },
  })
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
