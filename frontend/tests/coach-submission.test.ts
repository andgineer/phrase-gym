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

it('repeats a send whose answer never arrived under the same request', async () => {
  vi.mocked(api)
    .mockRejectedValueOnce(new TypeError('Failed to fetch'))
    .mockResolvedValueOnce({ request_id: 'kept', lesson_id: 'lesson-1' })
    .mockResolvedValueOnce({ request_id: 'next', lesson_id: 'lesson-1' })
  const coach = submission()
  expect(await coach.submit('strongly believe', lesson)).toBeNull()
  expect(coach.error.value).toBe('Failed to fetch')
  await coach.submit(' strongly believe\n', lesson)
  await coach.submit('strongly believe', lesson)
  const [lost, repeated, fresh] = sentIds()
  expect(repeated).toBe(lost)
  expect(fresh).not.toBe(lost)
})

it('starts a new request once the material changes or the server answered', async () => {
  vi.mocked(api)
    .mockRejectedValueOnce(new TypeError('Failed to fetch'))
    .mockRejectedValueOnce(new ApiError('This lesson is no longer available.', 404))
    .mockRejectedValueOnce(new TypeError('Failed to fetch'))
    .mockRejectedValueOnce(new TypeError('Failed to fetch'))
  const coach = submission()
  await coach.submit('strongly believe', lesson)
  await coach.submit('strongly believe', lesson)
  await coach.submit('strongly believe', lesson)
  await coach.submit('strongly believe', { kind: 'new', name: 'Elsewhere' })
  const [lost, answered, afterAnswer, otherLesson] = sentIds()
  expect(answered).toBe(lost)
  expect(coach.unavailable.value).toBe(false)
  expect(afterAnswer).not.toBe(lost)
  expect(otherLesson).not.toBe(afterAnswer)
})
