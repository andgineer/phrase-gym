import type { Page } from '@playwright/test'
import { extraPackage } from './extra-package'
import { expect, test } from './fixtures'
import { coachField, publishPackage } from './helpers'

test.use({ coachEnabled: false })

const lessons = (page: Page) => page.getByRole('combobox', { name: 'Lesson', exact: true })
const name = (page: Page) => page.getByRole('textbox', { name: 'Lesson name', exact: true })
const send = (page: Page) => page.getByRole('button', { name: 'Send', exact: true })
const confirmation = (page: Page) => page.getByRole('status')

test('a destination listing started before Send cannot roll back a newly accepted lesson', async ({
  page,
}) => {
  await publishPackage(page, extraPackage, 3)
  await page.goto('/#en/coach')
  await lessons(page).selectOption({ label: 'Create new lesson…' })
  await name(page).fill('Latest destination')
  await coachField(page).fill('Keep going.')

  let release!: () => void
  const held = new Promise<void>((resolve) => (release = resolve))
  let observe!: () => void
  const observed = new Promise<void>((resolve) => (observe = resolve))
  await page.route(
    '**/api/lessons/destinations?**',
    async (route) => {
      const response = await route.fetch()
      observe()
      await held
      await route.fulfill({ response })
    },
    { times: 1 },
  )
  await page.evaluate(() =>
    window.dispatchEvent(new StorageEvent('storage', { key: 'phrase-gym:library-deletion' })),
  )
  await observed
  try {
    const submission = page.waitForResponse('**/api/coach/requests')
    await send(page).click()
    const { lesson_id: lessonId } = await (await submission).json()
    await expect(lessons(page)).toHaveValue(lessonId)
    await expect(confirmation(page)).toHaveText('Saved for Coach.')
    const stale = page.waitForResponse('**/api/lessons/destinations?**')
    release()
    await stale

    await coachField(page).fill('The next phrase.')
    const requested = page.waitForRequest('**/api/coach/requests')
    await send(page).click()
    expect((await requested).postDataJSON().destination).toEqual({
      kind: 'existing',
      lesson_id: lessonId,
    })
    await expect(confirmation(page)).toHaveText('Saved for Coach.')
    await page.reload()
    await expect(lessons(page)).toHaveValue(lessonId)
  } finally {
    release()
  }
})

test('a send repeated after a lost response reuses its request and restores its lesson', async ({
  page,
}) => {
  await page.goto('/#en/coach')
  await name(page).fill('Recovered destination')
  await coachField(page).fill('Stable duplicate outcome.')
  const sent: string[] = []
  page.on('request', (request) => {
    if (request.url().endsWith('/api/coach/requests')) sent.push(request.postDataJSON().request_id)
  })
  await page.route(
    '**/api/coach/requests',
    async (route) => {
      const result = await route.fetch()
      expect(result.ok()).toBeTruthy()
      await route.abort()
    },
    { times: 1 },
  )
  await send(page).click()
  await expect(page.getByRole('alert')).toBeVisible()
  await send(page).click()
  await expect(confirmation(page)).toHaveText('Saved for Coach.')
  await expect(lessons(page).locator('option:checked')).toHaveText('Recovered destination')
  expect(sent).toHaveLength(2)
  expect(sent[1]).toBe(sent[0])
  const options = await page.request.get('/api/lessons/destinations?language=en')
  expect((await options.json()).map((lesson: { title: string }) => lesson.title)).toEqual([
    'Recovered destination',
  ])

  // The next deliberate Send of the same text is a new request.
  await coachField(page).fill('Stable duplicate outcome.')
  await send(page).click()
  await expect(confirmation(page)).toHaveText('Saved for Coach.')
  expect(sent).toHaveLength(3)
  expect(sent[2]).not.toBe(sent[0])
  const inbox = await (await page.request.get('/api/coach/inbox')).json()
  expect(inbox.pending).toBe(2)
})
