import { expect, test } from './fixtures'
import {
  coachField,
  nameFirstCoachLesson,
  importStatus,
  silentReference,
  reloadFresh,
} from './helpers'

test.use({ coachEnabled: false, viewport: { width: 390, height: 844 } })

const typed = 'by and large'

const card = (packageId: string) => ({
  item_id: packageId,
  target: 'by and large',
  explanation: '**by and large** means “mostly” or “in general”.',
  sentences: [
    {
      sentence_id: 's1',
      text: 'By and large, the plan worked.',
      hidden: [{ text: 'By and large' }],
      meaning: 'on the whole',
      hints: ['by / la...', 'and / large'],
    },
    {
      sentence_id: 's2',
      text: 'People liked the change, by and large.',
      hidden: [{ text: 'by and large' }],
      meaning: 'mostly',
      hints: ['b... / whole'],
    },
  ],
  usage_contexts: ['summing up'],
})

test('typed text waits for offline Coach; failures arrive with the facts and can be retried', async ({
  page,
}) => {
  const statusReads: string[] = []
  page.on('request', (request) => {
    if (request.method() === 'GET' && new URL(request.url()).pathname.startsWith('/api/imports'))
      statusReads.push(request.url())
  })
  await page.clock.install()
  await page.goto('/')
  await expect(
    page.getByText('Add your first phrase with Coach to begin.', { exact: true }),
  ).toBeVisible()
  await page.getByRole('link', { name: 'Coach', exact: true }).click()
  const field = page.getByRole('textbox', { name: 'Phrase or word for Coach' })
  const coach = page.getByRole('button', { name: 'Send', exact: true })
  await field.fill(typed)
  await nameFirstCoachLesson(page)
  const response = page.waitForResponse('**/api/coach/requests')
  await field.press('Enter')
  const { request_id: requestId } = await (await response).json()
  const saved = page.getByRole('status').filter({ hasText: 'Saved for Coach.' })
  await expect(saved).toBeVisible()
  await expect(field).toHaveValue('')
  await page.clock.runFor(5_000)
  await expect(saved).toHaveCount(0)
  // A second deliberate Send of the same text is its own request.
  const second = page.waitForResponse('**/api/coach/requests')
  await field.fill(typed.toUpperCase())
  await coach.click()
  const { request_id: secondId } = await (await second).json()
  expect(secondId).not.toBe(requestId)
  await expect(saved).toBeVisible()
  await page.clock.runFor(60_000)
  expect(await importStatus(page, requestId)).toMatchObject({ status: 'pending' })

  await page.request.post('/api/imports/coach/next')
  await page.request.post(`/api/imports/${requestId}/failure`, {
    data: { error: 'Codex is not logged in' },
  })
  await page.getByRole('navigation').getByRole('button', { name: 'Practice' }).click()
  const notices = page.getByRole('list', { name: 'Preparation problems' }).getByRole('listitem')
  await expect(notices).toHaveCount(1)
  await expect(notices).toContainText(
    'Coach could not prepare “by and large”: Codex is not logged in',
  )
  await expect(notices).toContainText('Retry it from the Coach page.')
  await page.getByRole('button', { name: `Dismiss notice about ${typed}` }).click()
  await expect(notices).toHaveCount(0)
  const facts = await (await page.request.get('/api/practice/facts?language=en')).json()
  expect(facts.notices).toEqual([])

  // Closing the Practice notice leaves the retry in Coach.
  await page.getByRole('navigation').getByRole('button', { name: 'Coach', exact: true }).click()
  const results = page.getByRole('list', { name: 'Coach results' }).getByRole('listitem')
  await expect(results).toContainText('English · Coach could not finish')
  await results.getByRole('button', { name: 'Retry', exact: true }).click()
  await expect(results).toHaveCount(0)
  expect(await importStatus(page, requestId)).toMatchObject({ status: 'pending', error: null })
  for (const id of [requestId, secondId]) {
    expect((await (await page.request.post('/api/imports/coach/next')).json()).package_id).toBe(id)
    await page.request.post(`/api/imports/${id}/result`, {
      data: {
        result_id: id,
        phrase: card(id),
        references: { s1: silentReference(), s2: silentReference() },
      },
    })
  }
  await page.getByRole('navigation').getByRole('button', { name: 'Practice' }).click()
  await expect(page.getByTestId('lesson-counts')).toHaveText('0 due · 1 new')
  await reloadFresh(page, '/#en/coach')
  await expect(results).toHaveCount(1)
  await expect(results).toContainText('English · Already in your Library')
  expect(statusReads).toEqual([])
})

test('a content rejection stays in Coach and bold help renders without asterisks', async ({
  page,
}) => {
  await page.goto('/#coach')
  const field = page.getByRole('textbox', { name: 'Phrase or word for Coach' })
  const coach = page.getByRole('button', { name: 'Send', exact: true })
  await nameFirstCoachLesson(page)
  for (const text of ['https://example.com/lesson', typed]) {
    await field.fill(text)
    await coach.click()
    await expect(page.getByRole('status').filter({ hasText: 'Saved for Coach.' })).toBeVisible()
  }
  const url = (await (await page.request.post('/api/imports/coach/next')).json()).package_id
  await page.request.post(`/api/imports/${url}/failure`, {
    data: { error: 'This is a web address, not an English word.', retry_helps: false },
  })
  const phrase = (await (await page.request.post('/api/imports/coach/next')).json()).package_id
  await page.request.post(`/api/imports/${phrase}/result`, {
    data: {
      result_id: phrase,
      phrase: card(phrase),
      references: { s1: silentReference(), s2: silentReference() },
    },
  })
  await reloadFresh(page)
  const results = page.getByRole('list', { name: 'Coach results' }).getByRole('listitem')
  await expect(results).toContainText('This is a web address, not an English word.')
  await expect(results.getByRole('button', { name: 'Retry' })).toHaveCount(0)
  await page.getByRole('navigation').getByRole('button', { name: 'Practice' }).click()
  await expect(page.getByRole('list', { name: 'Preparation problems' })).toHaveCount(0)

  await page.getByRole('navigation').getByRole('button', { name: 'Library', exact: true }).click()
  await page.getByRole('list', { name: 'Phrases' }).getByRole('button').first().click()
  const details = page.locator('section.phrase-details')
  await expect(details.locator('.answer-help strong')).toHaveText('by and large')
  await expect(details.locator('.answer-help')).not.toContainText('**')
})

test('text typed during a send stays for the next one; an unchanged draft is cleared', async ({
  page,
}) => {
  await page.goto('/#en/coach')
  const field = coachField(page)
  const saved = page.getByRole('status').filter({ hasText: 'Saved for Coach.' })
  await nameFirstCoachLesson(page)
  const sent: string[] = []
  let answer!: () => void
  const held = new Promise<void>((resolve) => (answer = resolve))
  await page.route('**/api/coach/requests', async (route) => {
    sent.push(route.request().postDataJSON().text)
    await held
    await route.continue()
  })
  await field.fill(typed)
  await field.press('Enter')
  await expect.poll(() => sent).toEqual([typed])
  await field.fill('reluctant')
  answer()
  await expect(saved).toBeVisible()
  await expect(field).toHaveValue('reluctant')

  await field.press('Enter')
  await expect(field).toHaveValue('')
  expect(sent).toEqual([typed, 'reluctant'])
})
