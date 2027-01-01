import type { Page } from '@playwright/test'
import { card, extraPackage, texts } from './extra-package'
import { installFakeMedia } from './fake-media'
import { expect, test } from './fixtures'
import {
  importPackage,
  journalTakes,
  revealAnswer,
  savedTakes,
  sentenceId,
  type JournalTake,
} from './helpers'
import { setSettings } from './practice-api'

const inputs = (page: Page) =>
  page.evaluate(() =>
    ((window as unknown as { __inputTracks?: { readyState: string }[] }).__inputTracks ?? []).map(
      (track) => track.readyState,
    ),
  )
const button = (page: Page, name: string) => card(page).getByRole('button', { name, exact: true })

async function startWithNewCards(page: Page, count: number) {
  await page.goto('/')
  await importPackage(page, extraPackage, 3)
  await setSettings(page, { daily_new_limit: count })
  await page.getByRole('button', { name: 'Start', exact: true }).click()
}

async function record(page: Page) {
  await button(page, 'Record a take').click()
  await expect(button(page, 'Stop recording')).toBeVisible()
}

test.beforeEach(async ({ page }) => {
  // Only a desktop input stays open between takes.
  await page.addInitScript(() => Object.defineProperty(navigator, 'maxTouchPoints', { value: 0 }))
  await installFakeMedia(page)
})

test('the input stays open for the next card and ends with the last one', async ({ page }) => {
  await startWithNewCards(page, 2)
  const answer = page.getByTestId('practice-phrase')
  await revealAnswer(page)
  await record(page)
  await button(page, 'Good').click()
  await expect(answer).toHaveCount(0)
  await expect(card(page)).toBeVisible()
  expect(await inputs(page)).toEqual(['live'])

  await revealAnswer(page)
  await record(page)
  await button(page, 'Good').click()
  await expect(card(page)).toHaveCount(0)
  await expect.poll(() => inputs(page)).toEqual(['ended'])
  for (const text of texts.slice(0, 2))
    await expect
      .poll(() => savedTakes(page, text))
      .toEqual([expect.objectContaining({ complete: true })])
})

test('Retry of a failed grade finishes the take recorded since', async ({ page }) => {
  await startWithNewCards(page, 1)
  await revealAnswer(page)
  await page.route('**/api/recordings', (route) => route.abort())
  const attempts: { id: string; takes: JournalTake[] }[] = []
  await page.route('**/api/practice/complete', async (route) => {
    const { completion_id: id } = route.request().postDataJSON()
    attempts.push({ id, takes: await journalTakes(page) })
    if (attempts.length > 1) return route.continue()
    return route.fulfill({ status: 503, json: { detail: 'Temporary grade failure' } })
  })
  await button(page, 'Good').click()
  const retry = button(page, 'Retry')
  await expect(retry).toBeEnabled()

  await page.evaluate(() => {
    const host = window as unknown as { __allowInput: () => void }
    const open = navigator.mediaDevices.getUserMedia
    const allowed = new Promise<void>((resolve) => (host.__allowInput = resolve))
    navigator.mediaDevices.getUserMedia = async () => {
      await allowed
      return open()
    }
  })
  await button(page, 'Record a take').click()
  await expect(retry).toBeDisabled()
  await page.evaluate(() => (window as unknown as { __allowInput: () => void }).__allowInput())
  await expect(button(page, 'Stop recording')).toBeVisible()
  await retry.click()

  await expect(card(page)).toHaveCount(0)
  expect(attempts).toHaveLength(2)
  expect(attempts[1]).toEqual({
    id: attempts[0].id,
    takes: [{ sentence_id: await sentenceId(page, texts[0]), status: 'pending', complete: true }],
  })
  await expect.poll(() => inputs(page)).toEqual(['ended'])
})

test('a take without audio is forgotten', async ({ page }) => {
  await startWithNewCards(page, 1)
  let uploads = 0
  page.on('request', (request) => {
    if (request.method() === 'POST' && request.url().endsWith('/api/recordings')) uploads++
  })
  await page.evaluate(() => {
    MediaRecorder.prototype.stop = function (this: MediaRecorder) {
      Object.assign(this, { state: 'inactive' })
      queueMicrotask(() => this.onstop?.(new Event('stop')))
    }
  })
  await record(page)
  await button(page, 'Stop recording').click()
  await expect(card(page).getByRole('alert')).toHaveText(
    'No audio was captured. Please record again.',
  )
  await expect(button(page, 'Record a take')).toBeEnabled()
  expect(await journalTakes(page)).toEqual([])

  // Startup sends every take kept here before it shows the page.
  await page.reload()
  await expect(page.getByRole('button', { name: 'Start', exact: true })).toBeVisible()
  await expect(page.getByRole('alert')).toHaveCount(0)
  expect(uploads).toBe(0)
})
