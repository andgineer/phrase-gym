import type { Page } from '@playwright/test'
import { extraPackage } from './extra-package'
import { installFakeMedia } from './fake-media'
import { expect, test } from './fixtures'
import { phraseId, publishPackage, rateNew, revealAnswer, freshRequestId } from './helpers'

test.use({ coachEnabled: false })

function latch() {
  let open!: () => void
  const wait = new Promise<void>((resolve) => (open = resolve))
  return { open, wait }
}

async function notifyDeletion(page: Page) {
  await page.evaluate(() =>
    window.dispatchEvent(new StorageEvent('storage', { key: 'phrase-gym:library-deletion' })),
  )
}

test('a recording save carries a pending deletion refresh and Today blocks stale pagination', async ({
  page,
}) => {
  await installFakeMedia(page)
  const item = extraPackage.lessons[0].phrases[0]
  const phrases = Array.from({ length: 7 }, (_, index) => ({
    ...item,
    item_id: `refresh-${index}`,
    text: `Refresh practice phrase ${index + 1}.`,
  }))
  await publishPackage(
    page,
    { ...extraPackage, lessons: [{ ...extraPackage.lessons[0], phrases }] },
    7,
  )
  const settings = await (await page.request.get('/api/settings')).json()
  expect(
    (
      await page.request.put('/api/settings', {
        data: { ...settings, daily_new_limit: 7 },
      })
    ).ok(),
  ).toBeTruthy()
  await page.goto('/')
  const releaseUpload = latch()
  await page.route(
    '**/api/recordings',
    async (route) => {
      await releaseUpload.wait
      await route.continue()
    },
    { times: 1 },
  )
  await page.getByRole('button', { name: 'Start' }).click()
  for (let index = 0; index < 6; index++) await rateNew(page)
  await revealAnswer(page)
  await page.getByRole('button', { name: 'Record a take' }).click()
  await expect(page.getByRole('button', { name: 'Stop recording' })).toBeVisible()
  await page.getByRole('button', { name: 'Again', exact: true }).click()
  await expect(page.getByTestId('pending-uploads')).toContainText('1 recording waiting')
  await page.getByRole('button', { name: 'See today’s phrases' }).click()
  const today = page.getByRole('list', { name: 'Today’s phrases' })
  const rows = today.locator('strong')
  await expect(rows).toHaveCount(5)
  const removed = await rows.first().innerText()
  const id = await phraseId(page, removed)
  const more = page.getByRole('button', { name: 'More', exact: true })

  const facts = await (await page.request.get('/api/practice/facts?language=en')).json()
  const history = await page.request.get(
    `/api/practice/studied?language=en&learning_date=${facts.learning_date}&limit=100`,
  )
  const expected = (await history.json()).items.slice(1).map((row: { text: string }) => row.text)

  const deletionFacts = latch()
  const releaseFacts = latch()
  const studiedRebase = latch()
  const releaseStudied = latch()
  await page.route(
    '**/api/practice/facts?**',
    async (route) => {
      deletionFacts.open()
      await releaseFacts.wait
      await route.continue()
    },
    { times: 1 },
  )
  await page.route('**/api/practice/studied?**', async (route) => {
    if (new URL(route.request().url()).searchParams.get('offset') !== '0') return route.continue()
    studiedRebase.open()
    await releaseStudied.wait
    await route.continue()
  })

  try {
    expect((await page.request.delete(`/api/phrases/${id}`)).ok()).toBeTruthy()
    await notifyDeletion(page)
    await deletionFacts.wait
    await expect(more).toBeDisabled()
    releaseUpload.open()
    await expect(page.getByTestId('today-recordings')).toHaveText('1 recording made')
    await studiedRebase.wait
    await expect(more).toBeDisabled()
  } finally {
    releaseUpload.open()
    releaseFacts.open()
    releaseStudied.open()
  }
  await expect(rows).toHaveText(expected.slice(0, 5))
  await expect(more).toBeEnabled()
  await more.click()
  await expect(rows).toHaveText(expected)
  await expect(today).not.toContainText(removed)
})

test('lesson pagination cannot supersede the replacement that clears a deleted filter', async ({
  page,
}) => {
  let selectedId = ''
  for (let index = 1; index <= 21; index++) {
    const response = await page.request.post('/api/coach/requests', {
      data: {
        request_id: freshRequestId(),
        text: `Temporary request ${index}.`,
        learning_language: 'en',
        destination: { kind: 'new', name: `Temporary lesson ${index}` },
      },
    })
    expect(response.ok()).toBeTruthy()
    if (index === 1) selectedId = (await response.json()).lesson_id
  }
  await page.goto('/#en/library')
  const picker = page.getByRole('combobox', { name: 'Lesson', exact: true })
  await picker.click()
  await page.getByRole('option', { name: 'Temporary lesson 1', exact: true }).click()
  const remove = page.getByRole('button', { name: 'Delete lesson', exact: true })
  await expect(remove).toBeEnabled()
  await picker.click()
  const more = page.getByRole('button', { name: 'More lessons', exact: true })
  await expect(more).toBeEnabled()

  const replacement = latch()
  const release = latch()
  await page.route('**/api/lessons?**', async (route) => {
    if (new URL(route.request().url()).searchParams.get('offset') !== '0') return route.continue()
    replacement.open()
    await release.wait
    await route.continue()
  })

  try {
    expect((await page.request.delete(`/api/lessons/${selectedId}`)).ok()).toBeTruthy()
    await notifyDeletion(page)
    await replacement.wait
    await expect(more).toBeDisabled()
    await expect(remove).toBeDisabled()
  } finally {
    release.open()
  }
  await expect(remove).toHaveCount(0)
  await expect(more).toHaveCount(0)
  await expect(page.getByRole('option', { name: 'All lessons' })).toHaveAttribute(
    'aria-selected',
    'true',
  )
})
