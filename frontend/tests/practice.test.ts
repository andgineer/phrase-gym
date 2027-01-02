import type { LearningLanguage } from '../src/languages'
import { ref } from 'vue'
import { beforeEach, expect, it, vi } from 'vitest'
import { ApiError, api } from '../src/api'
import { usePractice } from '../src/composables/usePractice'
import {
  completedPractice,
  openedState,
  progressLine,
  reviewedCard,
  updatedCard,
} from '../src/practiceReducer'
import type { Card, CompletionResult, PracticeState } from '../src/studyTypes'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()),
  api: vi.fn(),
}))

beforeEach(() => {
  vi.mocked(api).mockReset()
})

const progress = { due_completed: 3, due_allowance: 20, new_completed: 0, new_allowance: 5 }
function card(token: string, changes: Partial<Card> = {}): Card {
  return {
    view_token: token,
    phrase_id: `phrase-${token}`,
    sentence_id: `sentence-${token}`,
    mode: 'daily',
    kind: 'recall',
    stage: 'recall',
    closes_at: '2099-01-01T00:00:00+00:00',
    revealed: false,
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
    ...changes,
  }
}
const state = (current: Card | null, message: string | null = null): PracticeState => ({
  card: current,
  progress,
  message,
})
const body = (call: number) => JSON.parse(String(vi.mocked(api).mock.calls[call]![1]!.body))
const paths = () => vi.mocked(api).mock.calls.map(([path]) => path)

it('ignores a late card for a superseded appearance and reconciles replayed completions', () => {
  const view = openedState(state(card('current')))
  expect(updatedCard(view, card('old', { revealed: true }))).toBe(view)
  expect(updatedCard(view, card('current', { revealed: true }), true)).toMatchObject({
    detailsOpen: true,
    card: { revealed: true },
  })
  const pending = {
    completion_id: 'done-1',
    view_token: 'current',
    phrase_id: 'phrase-current',
    outcome: 'got_it' as const,
  }
  const receipt = { completion_id: 'done-1' } as CompletionResult['receipt']
  const next = state(card('next'))
  const answer = { receipt, replayed: false, state: next, counts: null }
  expect(completedPractice(view, pending, { ...answer, replayed: true, state: null })).toEqual({
    view,
    reconcile: true,
  })
  const moved = openedState(state(card('newer')))
  expect(completedPractice(moved, pending, answer).reconcile).toBe(true)
  expect(completedPractice(view, pending, answer)).toEqual({
    view: openedState(next),
    reconcile: false,
  })
})

it('looks back only at a finished card whose answer was shown', () => {
  const answer = { text: 'So far, so good.' } as Card['answer']
  const example = card('current', { stage: 'discover', revealed: true, answer })
  const view = openedState(state(example))
  const pending = {
    completion_id: 'done-1',
    view_token: 'current',
    phrase_id: 'phrase-current',
    outcome: 'continued' as const,
  }
  const result = (changes: Partial<CompletionResult['receipt']>): CompletionResult => ({
    receipt: { completion_id: 'done-1', skipped: false, rating: null, ...changes } as never,
    replayed: false,
    state: state(card('next')),
    counts: null,
  })
  expect(reviewedCard(view, pending, result({}))).toEqual({
    card: example,
    progress,
    outcome: 'continued',
    completionId: 'done-1',
  })
  expect(reviewedCard(view, pending, result({ rating: 'easy' }))?.outcome).toBe('easy')
  expect(reviewedCard(view, pending, result({ skipped: true }))?.outcome).toBe('skipped')
  expect(reviewedCard(view, pending, result({ completion_id: 'other' }))).toBeNull()
  expect(reviewedCard(openedState(state(card('current'))), pending, result({}))).toBeNull()
  expect(reviewedCard(openedState(state(card('next'))), pending, result({}))).toBeNull()
})

it('labels progress by mode and card kind', () => {
  expect(progressLine(card('a'), progress)).toBe('4 / 20 due')
  expect(progressLine(card('a', { kind: 'new' }), progress)).toBe('1 / 5 new')
})

it('completes once while saving and advances to the returned card', async () => {
  const practice = usePractice(ref<LearningLanguage>('en'))
  practice.view.value = openedState(state(card('first', { revealed: true })))
  let release!: (value: CompletionResult) => void
  vi.mocked(api).mockReturnValueOnce(new Promise((resolve) => (release = resolve)))
  const first = practice.complete('got_it')
  await practice.complete('not_yet')
  expect(api).toHaveBeenCalledTimes(1)
  const request = body(0)
  expect(request).toMatchObject({
    view_token: 'first',
    phrase_id: 'phrase-first',
    outcome: 'got_it',
  })
  release({
    receipt: { completion_id: request.completion_id } as CompletionResult['receipt'],
    replayed: false,
    state: state(card('second')),
    counts: null,
  })
  await first
  expect(practice.view.value.card?.view_token).toBe('second')
  expect(practice.busy.value).toBe(false)
})

it('keeps the card after a failed save and retries with the same completion ID', async () => {
  const practice = usePractice(ref<LearningLanguage>('en'))
  practice.view.value = openedState(state(card('first', { revealed: true })))
  vi.mocked(api).mockRejectedValueOnce(new ApiError('Service unavailable', 503))
  await practice.complete('effort')
  expect(practice.view.value.card?.view_token).toBe('first')
  expect(practice.error.value).toContain('retry to save it')
  const id = body(0).completion_id
  vi.mocked(api).mockResolvedValueOnce({
    receipt: { completion_id: id },
    replayed: false,
    state: state(null, "Today's practice is complete."),
  })
  await practice.retry()
  expect(body(1)).toEqual(body(0))
  expect(practice.view.value.card).toBeNull()
  expect(practice.view.value.message).toBe("Today's practice is complete.")
  expect(practice.pending.value).toBeNull()
})

it('reconciles a stale view conflict by reading the current view, never reopening Daily', async () => {
  const practice = usePractice(ref<LearningLanguage>('en'))
  vi.mocked(api).mockResolvedValueOnce(state(card('first', { revealed: true })))
  await practice.openDaily('lesson-1')
  vi.mocked(api)
    .mockRejectedValueOnce(new ApiError('This card is no longer current.', 409))
    .mockResolvedValueOnce(state(card('replacement')))
  await practice.complete('skipped')
  expect(paths()).toEqual([
    '/practice/daily',
    '/practice/complete',
    '/practice/current?language=en',
  ])
  expect(vi.mocked(api).mock.calls[2]![1]).toBeUndefined()
  expect(practice.view.value.card?.view_token).toBe('replacement')
  expect(practice.error.value).toContain('changed in another tab')
  expect(practice.pending.value).toBeNull()
})
