import { onUnmounted, ref } from 'vue'
import { ApiError, api } from '../api'
import type { components } from '../api.generated'
import type { LearningLanguage } from '../languages'

type CoachSubmission = components['schemas']['CoachSubmission']
type CoachRequest = components['schemas']['CoachRequest']
const confirmations: Record<CoachSubmission['outcome'], string> = {
  saved: 'Saved for Coach.',
  waiting: 'Already waiting for Coach.',
  in_library: 'Already in your Library.',
  rejected: 'Already checked: Coach could not add this. Its reason is in Coach.',
}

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

  function reset() {
    window.clearTimeout(hideConfirmation)
    confirmation.value = ''
    error.value = ''
    unavailable.value = false
  }

  async function submit(
    text: string,
    destination: CoachRequest['destination'],
  ): Promise<CoachSubmission | null> {
    const typed = coachText(text)
    if (!typed || sending.value) return null
    sending.value = true
    reset()
    try {
      const saved = await api<CoachSubmission>('/coach/requests', {
        method: 'POST',
        body: JSON.stringify({
          text: typed,
          learning_language: pageLanguage,
          destination,
        } satisfies CoachRequest),
      })
      await acknowledge(saved, destination)
      confirmation.value = confirmations[saved.outcome]
      hideConfirmation = window.setTimeout(() => (confirmation.value = ''), 4000)
      return saved
    } catch (cause) {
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
