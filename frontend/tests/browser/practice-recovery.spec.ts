import type { Page } from '@playwright/test'
import { installFakeMedia } from './fake-media'
import { finishDaily as finishDailyApi } from './practice-api'
import { expect, test } from './fixtures'
import { card, details, extraPackage, modeLine, openDetails, texts } from './extra-package'
import { rateNew, revealAnswer, importPackage, reloadFresh } from './helpers'

const press = (page: Page, name: string) => page.getByRole('button', { name, exact: true }).click()

// The server commits the press, but the browser never sees its response.
async function loseFirstExtraResponse(page: Page): Promise<string[]> {
  const operations: string[] = []
  await page.route('**/api/practice/extra', async (route) => {
    operations.push(route.request().postDataJSON().operation_id)
    if (operations.length > 1) return route.continue()
    await route.fetch()
    await route.abort()
  })
  return operations
}

async function limitNewToOne(page: Page) {
  const settings = await (await page.request.get('/api/settings')).json()
  await page.request.patch('/api/settings', { data: { ...settings, daily_new_limit: 1 } })
}
async function finishDaily(page: Page) {
  await limitNewToOne(page)
  await finishDailyApi(page)
  await reloadFresh(page)
}

test.beforeEach(async ({ page }) => installFakeMedia(page))

test('failed Extra stays on entry with a working Retry that reuses the operation ID', async ({
  page,
}) => {
  await page.goto('/')
  await importPackage(page, extraPackage, 3)
  await finishDaily(page)
  const operations = await loseFirstExtraResponse(page)
  await press(page, 'Extra')
  await expect(page.getByRole('alert')).toContainText('Extra was not confirmed; retry it.')
  await expect(card(page)).toHaveCount(0)
  await press(page, 'Retry')
  await expect(modeLine(page)).toHaveText('Extra · 2 / 2 new')
  await revealAnswer(page)
  await expect(card(page).getByRole('heading', { name: texts[1] })).toBeVisible()
  await expect(page.getByRole('alert')).toHaveCount(0)
  expect(operations).toHaveLength(2)
  expect(operations[1]).toBe(operations[0])
  await rateNew(page)
  await expect(card(page)).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Extra', exact: true })).toBeEnabled()
})

test('failed Practice open after leaving a Practice card stays on details with an error', async ({
  page,
}) => {
  await page.goto('/')
  await importPackage(page, extraPackage, 3)
  await openDetails(page, texts[0])
  await details(page).getByRole('button', { name: 'Practice' }).click()
  await expect(modeLine(page)).toHaveText('Practice')
  await press(page, 'Practice')
  await expect(card(page)).toHaveCount(0)
  await openDetails(page, texts[1])
  await page.route('**/api/practice/phrase', (route) => route.abort())
  await details(page).getByRole('button', { name: 'Practice' }).click()
  await expect(page.getByRole('alert')).toBeVisible()
  await expect(card(page)).toHaveCount(0)
  await expect(details(page).getByRole('heading', { name: texts[1] })).toBeVisible()
  await page.unroute('**/api/practice/phrase')
  await details(page).getByRole('button', { name: 'Practice' }).click()
  await expect(modeLine(page)).toHaveText('Practice')
  await revealAnswer(page)
  await expect(card(page).getByRole('heading', { name: texts[1] })).toBeVisible()
})

test('tab A Extra retry after tab B opened Practice leaves tab B Practice completable', async ({
  page,
  context,
}) => {
  await page.goto('/')
  await importPackage(page, extraPackage, 3)
  await finishDaily(page)
  const operations = await loseFirstExtraResponse(page)
  await press(page, 'Extra')
  await expect(page.getByRole('button', { name: 'Retry', exact: true })).toBeVisible()

  const other = await context.newPage()
  await installFakeMedia(other)
  await other.goto('/')
  await openDetails(other, texts[2])
  await details(other).getByRole('button', { name: 'Practice' }).click()
  await expect(modeLine(other)).toHaveText('Practice')

  await press(page, 'Retry')
  await expect(page.getByText('Extra was saved. Press Start to continue.')).toBeVisible()
  await expect(card(page)).toHaveCount(0)
  expect(operations).toEqual([operations[0], operations[0]])

  await rateNew(other)
  await expect(details(other).getByRole('heading', { name: texts[2] })).toBeVisible()
  await expect(details(other).getByText(/^Next due: /)).toBeVisible()
  await expect(other.getByRole('alert')).toHaveCount(0)

  await press(page, 'Start')
  await expect(modeLine(page)).toHaveText('Extra · 2 / 2 new')
})

test('a completion released after leaving the card never brings a stale card back', async ({
  page,
}) => {
  await page.goto('/')
  await importPackage(page, extraPackage, 3)
  await limitNewToOne(page)
  await press(page, 'Start')
  await revealAnswer(page)
  await expect(card(page).getByRole('heading', { name: texts[0] })).toBeVisible()
  let releaseCompletion!: () => void
  const completionHeld = new Promise<void>((resolve) => (releaseCompletion = resolve))
  await page.route('**/api/practice/complete', async (route) => {
    await completionHeld
    await route.continue()
  })
  const completed = page.waitForResponse('**/api/practice/complete')
  await rateNew(page, false, false)
  await press(page, 'Practice')
  await expect(card(page)).toHaveCount(0)
  releaseCompletion()
  expect((await completed).ok()).toBe(true)
  await expect(page.getByRole('button', { name: 'Extra', exact: true })).toBeEnabled()
  await expect(card(page)).toHaveCount(0)

  const operations = await loseFirstExtraResponse(page)
  await press(page, 'Extra')
  await expect(page.getByRole('alert')).toContainText('Extra was not confirmed; retry it.')
  await expect(card(page)).toHaveCount(0)
  await press(page, 'Retry')
  await expect(modeLine(page)).toHaveText('Extra · 2 / 2 new')
  await revealAnswer(page)
  await expect(card(page).getByRole('heading', { name: texts[1] })).toBeVisible()
  expect(operations).toEqual([operations[0], operations[0]])
})
