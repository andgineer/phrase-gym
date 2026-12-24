import type { Page } from '@playwright/test'
import { extraPackage } from './extra-package'
import { expect, test } from './fixtures'
import {
  coachField,
  libraryPhrase,
  publishPackage,
  silentReference,
  reloadFresh,
  phraseItem,
} from './helpers'

test.use({ coachEnabled: false })

const selector = (page: Page) => page.getByRole('combobox', { name: 'Lesson', exact: true })
const name = (page: Page) => page.getByRole('textbox', { name: 'Lesson name', exact: true })
const sendButton = (page: Page) => page.getByRole('button', { name: 'Send', exact: true })

async function send(page: Page, text: string) {
  await coachField(page).fill(text)
  const posted = page.waitForResponse('**/api/coach/requests')
  await sendButton(page).click()
  const response = await posted
  expect(response.ok()).toBeTruthy()
  await expect(page.getByRole('status').filter({ hasText: 'Saved for Coach.' })).toBeVisible()
  return (await response.json()) as { request_id: string; lesson_id: string }
}

async function complete(page: Page, requestId: string, text: string, basic = false) {
  const claim = await page.request.post('/api/imports/coach/next')
  expect(await claim.json()).toMatchObject({ package_id: requestId })
  const card = basic
    ? {
        basic: {
          target: text,
          text,
          hidden: text.split(' ').map((word) => ({ text: word.slice(1) })),
          instruction: 'Say the whole phrase.',
        },
      }
    : {
        phrase: {
          ...phraseItem(requestId, text, { hints: ['hold / g...', 'st... / pace'] }),
          usage_contexts: ['encouragement'],
        },
      }
  const result = await page.request.post(`/api/imports/${requestId}/result`, {
    data: { result_id: requestId, references: { s1: silentReference() }, ...card },
  })
  expect(await result.json()).toMatchObject({ status: 'added', added_count: 1 })
}

test('Coach persists per-language preferences and publishes each queued card to its own lesson', async ({
  page,
}) => {
  await page.goto('/#de/coach')
  await expect(name(page)).toBeVisible()
  await expect(selector(page)).toHaveCount(0)
  await coachField(page).fill('Tisch')
  await name(page).fill('   ')
  await expect(sendButton(page)).toBeDisabled()
  await name(page).fill('Deutsch')
  const german = await send(page, 'Tisch')
  await expect(selector(page)).toHaveValue(german.lesson_id)
  const germanFailure = await page.request.post(`/api/imports/${german.request_id}/failure`, {
    data: { error: 'fixture rejection', retry_helps: false },
  })
  expect(germanFailure.ok()).toBeTruthy()

  await publishPackage(
    page,
    {
      ...extraPackage,
      lessons: extraPackage.lessons.concat({
        lesson_id: 'check-in',
        title: 'Later course lesson',
        phrases: [{ ...extraPackage.lessons[0].phrases[0], item_id: 'other-item' }],
      }),
    },
    4,
  )
  await reloadFresh(page, '/#en/coach')
  await expect(selector(page).locator('option:checked')).toHaveText(
    'Later course lesson · Extra course',
  )
  const first = await send(page, 'Keep going.')
  await selector(page).selectOption({ label: 'Small talk · Extra course' })
  await page.reload()
  await expect(selector(page).locator('option:checked')).toHaveText('Small talk · Extra course')
  await selector(page).selectOption({ label: 'Create new lesson…' })
  await name(page).fill('Personal notes')
  const second = await send(page, 'by and large')
  await expect(selector(page)).toHaveValue(second.lesson_id)

  await complete(page, first.request_id, 'Keep going.')
  await complete(page, second.request_id, 'by and large', true)
  await page.goto('/#de/coach')
  await page.reload()
  await expect(selector(page)).toHaveValue(german.lesson_id)
  await page.goto('/#en/coach')
  await expect(selector(page)).toHaveValue(second.lesson_id)

  await page.goto('/#en/library')
  await libraryPhrase(page, 'Keep going.').click()
  await expect(page.getByText('Lesson: Later course lesson', { exact: true })).toBeVisible()
  await expect(page.getByText(/Source:/)).toHaveCount(0)
  await page.getByRole('button', { name: /Back/ }).click()
  await libraryPhrase(page, 'by and large').click()
  await expect(page.getByText('Lesson: Personal notes', { exact: true })).toBeVisible()
  await expect(page.getByText(/Source:/)).toHaveCount(0)
})

test('deleting an empty destination refreshes Coach and allows the same request to be sent elsewhere', async ({
  page,
}) => {
  await publishPackage(page, extraPackage, 3)
  await page.goto('/#en/coach')
  await selector(page).selectOption({ label: 'Create new lesson…' })
  await name(page).fill('Temporary')
  const queued = await send(page, 'Hold the pace.')
  await page.getByRole('navigation').getByRole('button', { name: 'Library' }).click()
  const picker = selector(page)
  await picker.click()
  await page.getByRole('option', { name: 'Temporary' }).click()
  await page.getByRole('button', { name: 'Delete lesson', exact: true }).click()
  await expect(
    page.getByRole('status').filter({ hasText: 'Deleted lesson “Temporary”.' }),
  ).toBeVisible()
  await expect(page.getByRole('dialog')).toHaveCount(0)
  expect(await (await page.request.post('/api/imports/coach/next')).json()).toBeNull()

  await page.getByRole('navigation').getByRole('button', { name: 'Coach' }).click()
  await expect(selector(page).locator('option:checked')).toHaveText('Small talk · Extra course')
  await page.getByRole('button', { name: 'Choose another lesson…' }).click()
  await expect(coachField(page)).toHaveValue('Hold the pace.')
  const recovered = await send(page, 'Hold the pace.')
  expect(recovered.request_id).not.toBe(queued.request_id)
  expect(recovered.lesson_id).not.toBe(queued.lesson_id)
  // The resend replaces the failed request, so its notice leaves the inbox.
  await expect(page.getByRole('list', { name: 'Coach results' })).toHaveCount(0)
  await complete(page, recovered.request_id, 'Hold the pace.')
})
