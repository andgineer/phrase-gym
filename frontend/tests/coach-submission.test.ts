import { beforeEach, expect, it, vi } from 'vitest'
import { ApiError, api } from '../src/api'
import { useCoachSubmission } from '../src/composables/useCoachSubmission'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()),
  api: vi.fn(),
}))

// A returned mock would be run by Vitest as an after-each cleanup hook.
beforeEach(() => {
  vi.mocked(api).mockReset()
  vi.stubGlobal('window', { setTimeout: () => 0, clearTimeout: () => undefined })
})

const lesson = { kind: 'existing', lesson_id: 'lesson-1' } as const
const sentIds = () =>
  vi.mocked(api).mock.calls.map(([, init]) => JSON.parse(String(init?.body)).request_id)

function submission() {
  return useCoachSubmission('en', async () => {})
}

it('gives every deliberate send of the same text its own request', async () => {
  vi.mocked(api).mockImplementation(async (_path, init) => ({
    request_id: JSON.parse(String(init?.body)).request_id,
    lesson_id: 'lesson-1',
  }))
  const coach = submission()
  await coach.submit('strongly believe', lesson)
  await coach.submit('strongly believe', lesson)
  const [first, second] = sentIds()
  expect(first).toMatch(/^coach-[0-9a-f-]{36}$/)
  expect(second).not.toBe(first)
  expect(coach.confirmation.value).toBe('Saved for Coach.')
})

const sent = () => vi.mocked(api).mock.calls.map(([, init]) => JSON.parse(String(init?.body)))

it('sends anew after a lost answer and repeats the lost send only on retry', async () => {
  vi.mocked(api)
    .mockRejectedValueOnce(new TypeError('Failed to fetch'))
    .mockResolvedValueOnce({ request_id: 'fresh', lesson_id: 'lesson-2' })
    .mockRejectedValueOnce(new TypeError('Failed to fetch'))
    .mockResolvedValueOnce({ request_id: 'kept', lesson_id: 'lesson-1' })
  const coach = submission()
  expect(await coach.submit('strongly believe', lesson)).toBeNull()
  expect(coach.error.value).toBe('Failed to fetch')
  expect(coach.unanswered.value?.text).toBe('strongly believe')
  await coach.submit('strongly believe', { kind: 'new', name: 'Elsewhere' })
  expect(coach.unanswered.value).toBeNull()
  expect(await coach.retry()).toBeNull()
  await coach.submit('strongly believe', lesson)
  const repeated = await coach.retry()
  expect(repeated?.text).toBe('strongly believe')
  const [lost, fresh, lostAgain, retried] = sent()
  expect(fresh.request_id).not.toBe(lost.request_id)
  expect(fresh.replay).toBe(false)
  expect(retried).toEqual({ ...lostAgain, replay: true })
  expect(lostAgain.request_id).not.toBe(fresh.request_id)
  expect(coach.unanswered.value).toBeNull()
  expect(coach.confirmation.value).toBe('Saved for Coach.')
})

it('drops a retry the server answered', async () => {
  vi.mocked(api)
    .mockRejectedValueOnce(new TypeError('Failed to fetch'))
    .mockRejectedValueOnce(new ApiError('Phrase Gym has no record of this send.', 410))
  const coach = submission()
  await coach.submit('strongly believe', lesson)
  expect(await coach.retry()).toBeNull()
  expect(coach.error.value).toBe('Phrase Gym has no record of this send.')
  expect(coach.unanswered.value).toBeNull()
  expect(coach.unavailable.value).toBe(false)
})

it('keeps a retry whose answer was lost again', async () => {
  vi.mocked(api).mockRejectedValue(new TypeError('Failed to fetch'))
  const coach = submission()
  await coach.submit('strongly believe', lesson)
  await coach.retry()
  await coach.retry()
  const [lost, ...retries] = sent()
  expect(retries.map((body) => body.request_id)).toEqual([lost.request_id, lost.request_id])
  expect(coach.unanswered.value?.request_id).toBe(lost.request_id)
})
