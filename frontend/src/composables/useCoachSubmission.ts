import { onUnmounted, ref } from 'vue'
import { ApiError, api } from '../api'
import type { components } from '../api.generated'
import type { LearningLanguage } from '../languages'

type CoachSubmission = components['schemas']['CoachSubmission']
type CoachRequest = components['schemas']['CoachRequest']
type Material = Omit<CoachRequest, 'request_id'>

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
  // A send the server may have saved without its answer arriving; repeating it reuses its ID.
  let unanswered: { material: string; requestId: string } | null = null

  function reset() {
    window.clearTimeout(hideConfirmation)
    confirmation.value = ''
    error.value = ''
    unavailable.value = false
  }

  async function submit(
    text: string,
    destination: CoachRequest['destination'],
    replaces: string | null = null,
  ): Promise<CoachSubmission | null> {
    const typed = coachText(text)
    if (!typed || sending.value) return null
    sending.value = true
    reset()
    const material: Material = {
      text: typed,
      learning_language: pageLanguage,
      destination,
      replaces,
    }
    const key = JSON.stringify(material)
    const requestId =
      unanswered?.material === key ? unanswered.requestId : `coach-${crypto.randomUUID()}`
    unanswered = { material: key, requestId }
    try {
      const saved = await api<CoachSubmission>('/coach/requests', {
        method: 'POST',
        body: JSON.stringify({ ...material, request_id: requestId } satisfies CoachRequest),
      })
      unanswered = null
      await acknowledge(saved, destination)
      confirmation.value = 'Saved for Coach.'
      hideConfirmation = window.setTimeout(() => (confirmation.value = ''), 4000)
      return saved
    } catch (cause) {
      if (cause instanceof ApiError) unanswered = null
      unavailable.value = cause instanceof ApiError && cause.status === 404
      error.value = cause instanceof Error ? cause.message : String(cause)
      return null
    } finally {
      sending.value = false
    }
  }

  onUnmounted(reset)
  return { sending, confirmation, error, unavailable, submit, reset }
}
