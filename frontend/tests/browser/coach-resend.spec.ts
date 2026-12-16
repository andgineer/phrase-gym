import type { Page } from '@playwright/test'
import { expect, test } from './fixtures'
import {
  coachField,
  coachOutcome,
  libraryPhrase,
  nameFirstCoachLesson,
  savingSettings,
} from './helpers'

const word = 'reluctant'
const cardText = 'She felt reluctant today.'
const tab = (page: Page, name: string) =>
  page.getByRole('navigation').getByRole('button', { name, exact: true })
const details = (page: Page) => page.locator('section.phrase-details')

async function sendWord(page: Page): Promise<string> {
  await tab(page, 'Coach').click()
  await coachField(page).fill(word)
  await nameFirstCoachLesson(page)
  const requested = page.waitForRequest('**/api/coach/requests')
  await page.getByRole('button', { name: 'Send', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: 'Saved for Coach.' })).toBeVisible()
  const requestId = (await requested).postDataJSON().request_id as string
  await expect.poll(() => coachOutcome(page, requestId), { timeout: 20_000 }).toBe('added')
  return requestId
}

async function openCard(page: Page) {
  await tab(page, 'Library').click()
  await libraryPhrase(page, cardText).click()
  await expect(details(page).getByRole('heading', { name: cardText })).toBeVisible()
}

test('a resent word after deleting its card follows the current help choice', async ({ page }) => {
  await page.goto('/#en/coach')
  const first = await sendWord(page)
  await openCard(page)
  await expect(details(page)).toContainText('Target: reluctant.')

  await tab(page, 'Settings').click()
  const help = page
    .getByRole('list', { name: 'Learning languages' })
    .getByRole('listitem')
    .filter({ hasText: 'English' })
    .getByRole('checkbox', { name: 'Help in Russian' })
  await expect(help).not.toBeChecked()
  await savingSettings(page, () => help.check())

  await openCard(page)
  await details(page).getByRole('button', { name: 'More actions' }).click()
  await details(page).getByRole('button', { name: 'Delete phrase…' }).click()
  await page
    .getByRole('dialog', { name: `Delete “${cardText}”?` })
    .getByRole('button', { name: 'Delete permanently' })
    .click()
  await expect(page.getByText(`Deleted “${cardText}”.`)).toBeVisible()

  const again = await sendWord(page)
  expect(again).not.toBe(first)
  await openCard(page)
  await expect(details(page)).toContainText('Цель: reluctant.')
  const lessons = await (await page.request.get('/api/lessons?language=en')).json()
  expect(lessons.items).toEqual([
    expect.objectContaining({ title: 'Coach practice', phrase_count: 1 }),
  ])
  await tab(page, 'Coach').click()
  await expect(page.getByRole('list', { name: 'Coach results' })).toHaveCount(0)
})
