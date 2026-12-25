import type { LearningLanguage } from '../src/languages'
import { nextTick, ref } from 'vue'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { ApiError, api } from '../src/api'
import { usePracticeSession } from '../src/composables/usePracticeSession'
import { openedState } from '../src/practiceReducer'
import type { Card, PracticeState } from '../src/studyTypes'

const media = vi.hoisted(() => ({
  capture: null as unknown as {
    capturing: { value: boolean }
    processing: { value: boolean }
    finish: () => void
  },
  stopPlayback: vi.fn(),
  playPrepared: vi.fn(),
}))

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()),
  api: vi.fn(),
}))
vi.mock('../src/takeTransfers', () => ({
  takeTransfers: { retain: vi.fn(), flush: vi.fn(async () => {}) },
}))
vi.mock('../src/composables/usePlayback', () => ({
  usePlayback: () => ({
    play: vi.fn(),
    preparePlay: () => media.playPrepared,
    compare: vi.fn(),
    compareTake: vi.fn(),
    stop: media.stopPlayback,
    active: ref(false),
    error: ref(''),
  }),
}))
// The recorder's stop event clears capturing before the final take is retained.
vi.mock('../src/composables/useCapture', () => ({
  useCapture: () => {
    const capturing = ref(false)
    const processing = ref(false)
    let stopping: Promise<void> | null = null
    let finish = () => {}
    media.capture = { capturing, processing, finish: () => finish() }
    return {
      capturing,
      processing,
      requesting: ref(false),
      error: ref(''),
      start: vi.fn(),
      release: vi.fn(),
      stop: async () => {
        if (capturing.value) {
          capturing.value = false
          processing.value = true
          stopping = new Promise<void>((resolve) => {
            finish = () => {
              processing.value = false
              stopping = null
              resolve()
            }
          })
        }
        if (stopping) await stopping
      },
    }
  },
}))

beforeEach(() => {
  vi.mocked(api).mockReset()
  media.stopPlayback.mockReset()
  media.playPrepared.mockReset()
  vi.stubGlobal('document', { hidden: false })
})
afterEach(() => vi.unstubAllGlobals())

const progress = { due_completed: 0, due_allowance: 20, new_completed: 0, new_allowance: 5 }
const card = (token: string, revealed = true): Card => ({
  view_token: token,
  phrase_id: `phrase-${token}`,
  sentence_id: `sentence-${token}`,
  mode: 'daily',
  kind: 'recall',
  stage: 'recall',
  closes_at: '2099-01-01T00:00:00+00:00',
  revealed,
  instruction: null,
  prompt: {
    text: 'Colleague asks: How is it going?',
    meaning: null,
    situation: null,
    partner_line: null,
  },
  hint: null,
  answer: null,
  return_days: null,
  recordings: [],
})
const state = (current: Card | null): PracticeState => ({ card: current, progress, message: null })
const revealed = (token: string): Card => ({
  ...card(token),
  answer: {
    target: 'so far, so good',
    text: 'So far, so good.',
    parts: [{ text: 'So far, so good.', target: true }],
    explanation: 'Going well up to now.',
    detailed_explanation: null,
    usage_contexts: [],
    reference_url: '/reference',
  },
})
const completions = () =>
  vi
    .mocked(api)
    .mock.calls.filter(([path]) => path === '/practice/complete')
    .map(([, init]) => JSON.parse(String(init!.body)))

function answerCompletion(next: Card | null) {
  vi.mocked(api).mockImplementation(async (path, init) => {
    if (path !== '/practice/complete') throw new Error(`unexpected ${path}`)
    const request = JSON.parse(String(init!.body))
    return {
      receipt: { completion_id: request.completion_id },
      replayed: false,
      state: state(next),
    }
  })
}

it('a second tap while the take is finishing sends one completion for the original card', async () => {
  const session = usePracticeSession(ref<LearningLanguage>('en'), ref(false))
  session.practice.view.value = openedState(state(card('a')))
  media.capture.capturing.value = true
  answerCompletion(card('b', false))
  const first = session.complete('skipped')
  const second = session.complete('skipped')
  await second
  expect(session.completing.value).toBe(true)
  expect(completions()).toEqual([])
  media.capture.finish()
  await first
  expect(completions().map((request) => [request.view_token, request.outcome])).toEqual([
    ['a', 'skipped'],
  ])
  expect(session.practice.view.value.card?.view_token).toBe('b')
  expect(session.completing.value).toBe(false)
})

it('waits for a stop already in progress before sending the rating', async () => {
  const session = usePracticeSession(ref<LearningLanguage>('en'), ref(false))
  session.practice.view.value = openedState(state(card('a')))
  media.capture.capturing.value = true
  const stopped = session.capture.stop()
  expect(media.capture.processing.value).toBe(true)
  answerCompletion(null)
  const rating = session.complete('got_it')
  await Promise.resolve()
  expect(completions()).toEqual([])
  media.capture.finish()
  await Promise.all([stopped, rating])
  expect(completions().map((request) => [request.view_token, request.outcome])).toEqual([
    ['a', 'got_it'],
  ])
})

it('drops a completion whose card was replaced while the take was finishing', async () => {
  const session = usePracticeSession(ref<LearningLanguage>('en'), ref(false))
  session.practice.view.value = openedState(state(card('a')))
  media.capture.capturing.value = true
  answerCompletion(null)
  const rating = session.complete('effort')
  session.practice.view.value = openedState(state(card('replacement', false)))
  media.capture.finish()
  await rating
  expect(completions()).toEqual([])
  expect(session.completing.value).toBe(false)
})

it('cancels old-phrase playback when a conflict reconciles to another card', async () => {
  const session = usePracticeSession(ref<LearningLanguage>('en'), ref(false))
  session.practice.view.value = openedState(state(card('a', false)))
  await nextTick()
  media.stopPlayback.mockClear()
  vi.mocked(api)
    .mockRejectedValueOnce(new ApiError('This card is no longer current.', 409))
    .mockResolvedValueOnce(state(card('b', false)))
  await session.practice.reveal()
  await nextTick()
  expect(session.practice.view.value.card?.view_token).toBe('b')
  expect(media.stopPlayback).toHaveBeenCalled()
})

it('a second Reveal while awaiting confirmation requests and plays one reference', async () => {
  const session = usePracticeSession(ref<LearningLanguage>('en'), ref(true))
  session.practice.view.value = openedState(state(card('a', false)))
  let respond!: (updated: Card) => void
  vi.mocked(api).mockReturnValueOnce(new Promise<Card>((resolve) => (respond = resolve)))
  const first = session.reveal()
  await session.reveal()
  expect(api).toHaveBeenCalledOnce()
  expect(media.playPrepared).not.toHaveBeenCalled()
  respond(revealed('a'))
  await first
  expect(media.playPrepared).toHaveBeenCalledExactlyOnceWith('/reference')
})

it('a late completion cannot reenable Reveal while the new card is revealing', async () => {
  const session = usePracticeSession(ref<LearningLanguage>('en'), ref(true))
  session.practice.view.value = openedState(state(card('a')))
  const next = state(card('b', false))
  let acknowledgeCompletion!: () => void
  let acknowledgeReveal!: (updated: Card) => void
  const heldCompletion = new Promise<void>((resolve) => (acknowledgeCompletion = resolve))
  const heldReveal = new Promise<Card>((resolve) => (acknowledgeReveal = resolve))
  vi.mocked(api)
    .mockImplementationOnce(async (_path, init) => {
      await heldCompletion
      return {
        receipt: { completion_id: JSON.parse(String(init!.body)).completion_id },
        replayed: false,
        state: next,
      }
    })
    .mockResolvedValueOnce(next)
    .mockReturnValueOnce(heldReveal)

  const completion = session.practice.complete('skipped')
  session.practice.closeCard()
  await session.practice.openDaily()
  const revealing = session.reveal()
  acknowledgeCompletion()
  await completion
  expect(session.practice.cardBusy.value).toBe(true)
  await session.reveal()
  expect(vi.mocked(api).mock.calls.map(([path]) => path)).toEqual([
    '/practice/complete',
    '/practice/daily',
    '/practice/reveal',
  ])
  acknowledgeReveal(revealed('b'))
  await revealing
  expect(media.playPrepared).toHaveBeenCalledExactlyOnceWith('/reference')
})

it('a reveal conflict stays silent even when reconciliation shows the answer on the same view', async () => {
  const session = usePracticeSession(ref<LearningLanguage>('en'), ref(true))
  session.practice.view.value = openedState(state(card('a', false)))
  vi.mocked(api)
    .mockRejectedValueOnce(new ApiError('This card changed.', 409))
    .mockResolvedValueOnce(state(revealed('a')))
  await session.reveal()
  expect(session.practice.view.value.card?.answer?.reference_url).toBe('/reference')
  expect(media.playPrepared).not.toHaveBeenCalled()
})

it('Stop retains the finishing take and cancels playback before leaving the card', async () => {
  const session = usePracticeSession(ref<LearningLanguage>('en'), ref(false))
  session.practice.view.value = openedState(state({ ...card('a', false), mode: 'extra' }))
  media.capture.capturing.value = true
  let left = false
  const stopping = session.leave().then(() => (left = true))
  await Promise.resolve()
  expect(left).toBe(false)
  media.capture.finish()
  await stopping
  expect(media.capture.processing.value).toBe(false)
  expect(media.stopPlayback).toHaveBeenCalled()
  expect(api).not.toHaveBeenCalled()
})

it('a card left open past its learning day keeps its last take and closes on return', async () => {
  const session = usePracticeSession(ref<LearningLanguage>('en'), ref(false))
  session.practice.view.value = openedState(state(card('a')))
  await session.leaveOldCard()
  expect(session.practice.view.value.card?.view_token).toBe('a')
  const old = { ...card('a'), closes_at: new Date(Date.now() - 1).toISOString() }
  session.practice.view.value = openedState(state(old))
  media.capture.capturing.value = true
  const leaving = session.leaveOldCard()
  await Promise.resolve()
  expect(session.practice.view.value.card?.view_token).toBe('a')
  media.capture.finish()
  await leaving
  expect(session.practice.view.value.card).toBeNull()
  expect(api).not.toHaveBeenCalled()
})
