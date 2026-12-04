import type { Page } from '@playwright/test'
import { details, extraPackage, modeLine, openDetails, texts } from './extra-package'
import { expect, test } from './fixtures'
import { importPackage, phraseId, revealAnswer, reloadFresh } from './helpers'
import { finishDaily, setSettings } from './practice-api'

type PlaybackEvents = { ended: string[]; attempted: string[]; handledResponses: string[] }
type PlaybackWindow = Window & { referencePlayback: PlaybackEvents }

const referenceUrl = async (page: Page, text: string) =>
  `/api/phrases/${await phraseId(page, text)}/reference`
const observedPlayback = (page: Page) =>
  page.evaluate(() => (window as unknown as PlaybackWindow).referencePlayback)
const settings = (page: Page) => page.getByRole('button', { name: 'Settings', exact: true })
const start = (page: Page) => page.getByRole('button', { name: 'Start', exact: true })

async function holdResponse(page: Page, path: string, method: string) {
  let release!: () => void
  const held = new Promise<void>((resolve) => (release = resolve))
  let committed = false
  await page.route(`**${path}`, async (route) => {
    if (route.request().method() !== method) return route.continue()
    const response = await route.fetch()
    committed = response.ok()
    await held
    await route.fulfill({
      response,
      headers: { ...response.headers(), 'x-test-held-response': path },
    })
  })
  return { release, committed: () => committed }
}

async function expectHandledResponse(page: Page, path: string) {
  await expect.poll(async () => (await observedPlayback(page)).handledResponses).toContain(path)
}

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => {
    const nativeAudio = window.Audio
    const events: PlaybackEvents = { ended: [], attempted: [], handledResponses: [] }
    ;(window as unknown as PlaybackWindow).referencePlayback = events
    // Each element still uses native decoding, playback and events with the fixture's mute.
    window.Audio = function (source?: string) {
      const audio = new nativeAudio(source)
      const play = audio.play.bind(audio)
      audio.play = () => {
        events.attempted.push(audio.getAttribute('src') ?? '')
        return play()
      }
      audio.addEventListener('ended', () => events.ended.push(new URL(audio.currentSrc).pathname))
      return audio
    } as unknown as typeof Audio
    const json = Response.prototype.json
    Response.prototype.json = async function () {
      const value = await json.call(this)
      const heldResponse = this.headers.get('x-test-held-response')
      // Let the application's continuations consume the parsed body before asserting silence.
      if (heldResponse) setTimeout(() => events.handledResponses.push(heldResponse), 0)
      return value
    }
  })
})

test('a confirmed settings save applies after leaving Settings during the request', async ({
  page,
}) => {
  await page.goto('/')
  await importPackage(page, extraPackage, 3)
  await settings(page).click()
  const reference = await referenceUrl(page, texts[0])
  const path = '/api/settings'
  const save = await holdResponse(page, path, 'PUT')
  try {
    await page.getByRole('checkbox', { name: 'Play reference on Reveal' }).check()
    await page.getByRole('button', { name: 'Save settings' }).click()
    await expect.poll(save.committed).toBe(true)
    await page.getByRole('button', { name: 'Practice', exact: true }).click()
    await start(page).click()
    await expect(page.getByRole('button', { name: 'Reveal', exact: true })).toBeVisible()
  } finally {
    save.release()
  }
  await expectHandledResponse(page, path)
  await revealAnswer(page)
  await expect.poll(async () => (await observedPlayback(page)).ended).toEqual([reference])
})

test('reopening Settings during a save waits for a fresh draft before the next save', async ({
  page,
}) => {
  await page.goto('/')
  await importPackage(page, extraPackage, 3)
  await settings(page).click()
  const preference = page.getByRole('checkbox', { name: 'Play reference on Reveal', exact: true })
  await expect(preference).toHaveAccessibleDescription(
    'When enabled, only your take plays after recording.',
  )
  const save = page.getByRole('button', { name: 'Save settings' })
  const practice = page.getByRole('button', { name: 'Practice', exact: true })
  let release!: () => void
  const held = new Promise<void>((resolve) => (release = resolve))
  let saves = 0
  await page.route('**/api/settings', async (route) => {
    if (route.request().method() === 'PUT') {
      saves++
      await held
    }
    await route.continue()
  })
  try {
    await preference.check()
    await save.click()
    await expect.poll(() => saves).toBe(1)
    await expect(save).toBeDisabled()
    await save.dispatchEvent('click')
    await practice.click()
    await expect(start(page)).toBeVisible()
    await settings(page).click()
    await expect(page.getByRole('status').filter({ hasText: 'Saving settings…' })).toBeVisible()
    await expect(preference).toHaveCount(0)
    await expect(save).toHaveCount(0)
  } finally {
    release()
  }
  await expect(preference).toBeChecked()
  await preference.uncheck()
  await save.click()
  await expect(page.getByRole('status').filter({ hasText: 'Settings saved.' })).toBeVisible()
  expect(saves).toBe(2)
  expect(await (await page.request.get('/api/settings')).json()).toMatchObject({
    autoplay_reference_on_reveal: false,
  })
  await practice.click()
  await start(page).click()
  await revealAnswer(page)
  expect((await observedPlayback(page)).attempted).toEqual([])
})

test('saved Reveal playback starts off and skips resumed and previously rated cards', async ({
  page,
}) => {
  await page.goto('/')
  await importPackage(page, extraPackage, 3)
  const preference = page.getByRole('checkbox', { name: 'Play reference on Reveal' })
  const save = page.getByRole('button', { name: 'Save settings' })
  const answer = page.getByTestId('practice-phrase')
  const first = await referenceUrl(page, texts[0])
  const second = await referenceUrl(page, texts[1])
  await settings(page).click()
  await expect(preference).not.toBeChecked()
  await page.getByRole('button', { name: 'Practice', exact: true }).click()
  await start(page).click()
  await revealAnswer(page)
  await expect(answer).toHaveText(texts[0])
  expect((await observedPlayback(page)).attempted).toEqual([])
  await page.getByRole('button', { name: 'Ref', exact: true }).click()
  await expect.poll(async () => (await observedPlayback(page)).ended).toEqual([first])

  await settings(page).click()
  await preference.check()
  await save.click()
  await expect(page.getByRole('status').filter({ hasText: 'Settings saved.' })).toBeVisible()
  await page.getByRole('button', { name: 'Practice', exact: true }).click()
  await start(page).click()
  await expect(answer).toHaveText(texts[0])
  expect((await observedPlayback(page)).attempted).toEqual([first])
  await page.getByRole('button', { name: 'Good', exact: true }).click()
  await expect(answer).toHaveCount(0)
  await revealAnswer(page)
  await expect(answer).toHaveText(texts[1])
  await expect.poll(async () => (await observedPlayback(page)).ended).toEqual([first, second])
  await page.getByRole('button', { name: 'Previous card', exact: true }).click()
  await expect(answer).toHaveText(texts[0])
  await page.getByRole('button', { name: 'Next card', exact: true }).click()
  await expect(answer).toHaveText(texts[1])
  expect((await observedPlayback(page)).attempted).toEqual([first, second])

  await settings(page).click()
  await page.reload()
  await expect(preference).toBeChecked()
  await preference.uncheck()
  await save.click()
  await expect(page.getByRole('status').filter({ hasText: 'Settings saved.' })).toBeVisible()
  await page.reload()
  await expect(preference).not.toBeChecked()
  await page.getByRole('button', { name: 'Practice', exact: true }).click()
  await start(page).click()
  await expect(answer).toHaveText(texts[1])
  await page.getByRole('button', { name: 'Good', exact: true }).click()
  await expect(answer).toHaveCount(0)
  await revealAnswer(page)
  await expect(answer).toHaveText(texts[2])
  expect((await observedPlayback(page)).attempted).toEqual([])
})

test.describe('touch practice', () => {
  test.use({ hasTouch: true, isMobile: true, viewport: { width: 390, height: 844 } })

  test('plays the reference on an explicit reveal in Extra and phrase practice', async ({
    page,
  }) => {
    await page.goto('/')
    await setSettings(page, { daily_new_limit: 1, autoplay_reference_on_reveal: true })
    await importPackage(page, extraPackage, 3, true)
    await finishDaily(page)
    await reloadFresh(page)
    const first = await referenceUrl(page, texts[0])
    const second = await referenceUrl(page, texts[1])
    await page.getByRole('button', { name: 'Extra', exact: true }).tap()
    await expect(modeLine(page)).toHaveText('Extra · 2 / 2 new')
    await revealAnswer(page, true)
    await expect.poll(async () => (await observedPlayback(page)).ended).toEqual([second])
    await openDetails(page, texts[0], true)
    await details(page).getByRole('button', { name: 'Practice' }).tap()
    await expect(modeLine(page)).toHaveText('Practice')
    await revealAnswer(page, true)
    await expect.poll(async () => (await observedPlayback(page)).ended).toEqual([second, first])
    expect((await observedPlayback(page)).attempted).toEqual([second, first])
  })
})

test('a rejected or abandoned Reveal never starts playback', async ({ page }) => {
  await page.goto('/')
  await setSettings(page, { autoplay_reference_on_reveal: true })
  await importPackage(page, extraPackage, 3)
  await page.reload()
  await start(page).click()
  const reveal = page.getByRole('button', { name: 'Reveal', exact: true })
  await page.route('**/api/practice/reveal', (route) =>
    route.fulfill({ status: 503, json: { detail: 'Reveal temporarily unavailable' } }),
  )
  await reveal.click()
  await expect(page.getByRole('alert')).toContainText('Reveal temporarily unavailable')
  await expect(reveal).toBeEnabled()
  expect((await observedPlayback(page)).attempted).toEqual([])
  await page.unroute('**/api/practice/reveal')

  const path = '/api/practice/reveal'
  const delayed = await holdResponse(page, path, 'POST')
  try {
    await reveal.click()
    await expect.poll(delayed.committed).toBe(true)
    await expect(reveal).toBeDisabled()
    await expect(page.getByTestId('practice-phrase')).toHaveCount(0)
    expect((await observedPlayback(page)).attempted).toEqual([])
    await page.getByRole('button', { name: 'Practice', exact: true }).click()
    await start(page).click()
    await expect(page.getByTestId('practice-phrase')).toHaveText(texts[0])
  } finally {
    delayed.release()
  }
  await expectHandledResponse(page, path)
  expect((await observedPlayback(page)).attempted).toEqual([])
})
