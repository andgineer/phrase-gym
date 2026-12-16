import { onUnmounted, ref } from 'vue'
import { ApiError, api } from '../api'
import type { components } from '../api.generated'
import type { LearningLanguage } from '../languages'

type CoachSubmission = components['schemas']['CoachSubmission']
type CoachRequest = components['schemas']['CoachRequest']

export const coachText = (text: string) => text.replace(/[\r\n]+/g, ' ').trim()

// A send captures the page's language; App remounts the page that uses this when it changes.
export function useCoachSubmission(
  pageLanguage: LearningLanguage,
  acknowledge: (saved: CoachSubmission, destination: CoachRequest['destination']) => Promise<void>,
) {
  const sending = ref(false)
  const confirmation = ref('')
  const error = ref('')
  const unavailable = ref(false)
  let hideConfirmation: number | undefined
  // A send the server may have saved without its answer arriving; only Retry sending repeats it.
  const unanswered = ref<CoachRequest | null>(null)

  function reset() {
    window.clearTimeout(hideConfirmation)
    confirmation.value = ''
    error.value = ''
    unavailable.value = false
  }

  async function post(request: CoachRequest): Promise<CoachSubmission | null> {
    sending.value = true
    reset()
    unanswered.value = request
    try {
      const saved = await api<CoachSubmission>('/coach/requests', {
        method: 'POST',
        body: JSON.stringify(request),
      })
      unanswered.value = null
      await acknowledge(saved, request.destination)
      confirmation.value = 'Saved for Coach.'
      hideConfirmation = window.setTimeout(() => (confirmation.value = ''), 4000)
      return saved
    } catch (cause) {
      if (cause instanceof ApiError) unanswered.value = null
      unavailable.value = cause instanceof ApiError && cause.status === 404
      error.value = cause instanceof Error ? cause.message : String(cause)
      return null
    } finally {
      sending.value = false
    }
  }

  // Every deliberate send is a new request that captures the current choices.
  async function submit(
    text: string,
    destination: CoachRequest['destination'],
    replaces: string | null = null,
  ): Promise<CoachSubmission | null> {
    const typed = coachText(text)
    if (!typed || sending.value) return null
    return post({
      request_id: `coach-${crypto.randomUUID()}`,
      text: typed,
      learning_language: pageLanguage,
      destination,
      replaces,
      replay: false,
    })
  }

  async function retry(): Promise<CoachRequest | null> {
    const request = unanswered.value
    if (!request || sending.value) return null
    return (await post({ ...request, replay: true })) ? request : null
  }

  onUnmounted(reset)
  return { sending, confirmation, error, unavailable, unanswered, submit, retry, reset }
}
