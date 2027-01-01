import type { Page } from '@playwright/test'
import { extraPackage } from './extra-package'
import { expect, test } from './fixtures'
import { coachField, freshRequestId, publishPackage, silentReference } from './helpers'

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

const typed = 'by and large'
const card = (requestId: string) => ({
  result_id: requestId,
  references: { s1: silentReference(), s2: silentReference() },
  phrase: {
    item_id: requestId,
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
  },
})
const retrySending = (page: Page) => page.getByRole('button', { name: 'Retry sending' })

async function claim(page: Page) {
  return (await page.request.post('/api/imports/coach/next')).json()
}

async function finish(page: Page, requestId: string, outcome: 'card' | 'rejection') {
  const response =
    outcome === 'card'
      ? await page.request.post(`/api/imports/${requestId}/result`, { data: card(requestId) })
      : await page.request.post(`/api/imports/${requestId}/failure`, {
          data: { error: 'Not English', retry_helps: false },
        })
  return response.status()
}

async function lessonTitles(page: Page) {
  const options = await page.request.get('/api/lessons/destinations?language=en')
  return (await options.json()).map((lesson: { title: string }) => lesson.title)
}

// Sends from the page into a new lesson while the server's answer is lost on the way back.
async function loseSend(page: Page, lesson: string, afterOthers = false) {
  const sent: Array<{ request_id: string; replay: boolean }> = []
  page.on('request', (request) => {
    if (request.url().endsWith('/api/coach/requests')) sent.push(request.postDataJSON())
  })
  if (afterOthers) await lessons(page).selectOption({ label: 'Create new lesson…' })
  await name(page).fill(lesson)
  await coachField(page).fill(typed)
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
  await expect(retrySending(page)).toBeVisible()
  await expect(coachField(page)).toHaveValue(typed)
  return sent
}

for (const outcome of ['waiting', 'rejected', 'already in another lesson'] as const) {
  test(`Retry sending answers a lost send ${outcome} with its own new lesson`, async ({ page }) => {
    const earlier = freshRequestId()
    const created = await page.request.post('/api/coach/requests', {
      data: {
        request_id: earlier,
        text: typed,
        learning_language: 'en',
        destination: { kind: 'new', name: 'Earlier' },
      },
    })
    expect(created.ok()).toBeTruthy()
    expect((await claim(page)).package_id).toBe(earlier)
    expect(await finish(page, earlier, 'card')).toBe(200)
    await page.goto('/#en/coach')
    const sent = await loseSend(page, 'Recovered destination', true)
    const lost = sent[0].request_id
    if (outcome !== 'waiting') {
      expect((await claim(page)).package_id).toBe(lost)
      expect(await finish(page, lost, outcome === 'rejected' ? 'rejection' : 'card')).toBe(200)
      const inbox = await (await page.request.get('/api/coach/inbox')).json()
      expect(inbox.items.map((item: { outcome: string }) => item.outcome)).toEqual([
        outcome === 'rejected' ? 'rejected' : 'in_library',
      ])
    }

    await retrySending(page).click()
    await expect(confirmation(page)).toHaveText('Saved for Coach.')
    await expect(retrySending(page)).toHaveCount(0)
    await expect(coachField(page)).toHaveValue('')
    await expect(lessons(page).locator('option:checked')).toHaveText('Recovered destination')
    expect(sent.map((body) => [body.request_id, body.replay])).toEqual([
      [lost, false],
      [lost, true],
    ])

    await coachField(page).fill('The next phrase.')
    await send(page).click()
    await expect(confirmation(page)).toHaveText('Saved for Coach.')
    expect(sent[2].request_id).not.toBe(lost)
    expect(sent[2]).toMatchObject({ replay: false, destination: { kind: 'existing' } })
    expect((await lessonTitles(page)).sort()).toEqual(['Earlier', 'Recovered destination'])
  })
}

test('a Send after a lost answer is a new request with the current choices', async ({ page }) => {
  await page.goto('/#en/coach')
  const sent = await loseSend(page, 'First lesson')
  const settings = await (await page.request.get('/api/settings')).json()
  const changed = await page.request.patch('/api/settings', {
    data: { ...settings, translation: { ...settings.translation, en: true } },
  })
  expect(changed.ok()).toBeTruthy()
  await name(page).fill('Second lesson')
  await send(page).click()
  await expect(confirmation(page)).toHaveText('Saved for Coach.')
  await expect(retrySending(page)).toHaveCount(0)
  const [lost, fresh] = sent
  expect(fresh.request_id).not.toBe(lost.request_id)
  expect(fresh).toMatchObject({
    replay: false,
    destination: { kind: 'new', name: 'Second lesson' },
  })

  const first = await claim(page)
  expect([first.package_id, first.translation]).toEqual([lost.request_id, false])
  expect(await finish(page, lost.request_id, 'rejection')).toBe(200)
  const second = await claim(page)
  expect([second.package_id, second.translation]).toEqual([fresh.request_id, true])
})

for (const evidence of ['card deleted', 'rejection dismissed'] as const) {
  test(`Retry sending after the ${evidence} revives nothing`, async ({ page }) => {
    await page.goto('/#en/coach')
    const sent = await loseSend(page, 'Short-lived lesson')
    const lost = sent[0].request_id
    expect((await claim(page)).package_id).toBe(lost)
    if (evidence === 'card deleted') {
      expect(await finish(page, lost, 'card')).toBe(200)
      const phrases = await (await page.request.get('/api/phrases?language=en')).json()
      expect((await page.request.delete(`/api/phrases/${phrases.items[0].id}`)).ok()).toBeTruthy()
    } else {
      expect(await finish(page, lost, 'rejection')).toBe(200)
      expect((await page.request.post(`/api/coach/requests/${lost}/dismiss`)).ok()).toBeTruthy()
    }

    await retrySending(page).click()
    await expect(page.getByRole('alert')).toContainText('Phrase Gym has no record of this send.')
    await expect(retrySending(page)).toHaveCount(0)
    await expect(coachField(page)).toHaveValue(typed)
    expect(sent[1]).toMatchObject({ request_id: lost, replay: true })
    expect(await finish(page, lost, 'card')).toBe(404)
    expect(await finish(page, lost, 'rejection')).toBe(404)
    const phrases = await (await page.request.get('/api/phrases?language=en')).json()
    expect(phrases.items).toEqual([])
    const inbox = await (await page.request.get('/api/coach/inbox')).json()
    expect(inbox).toEqual({ items: [], pending: 0 })
  })
}
