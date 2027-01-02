import { computed, ref, type Ref } from 'vue'
import { ApiError, api } from '../api'
import type { LearningLanguage } from '../languages'
import { postPractice } from '../practiceApi'
import { keepCounts } from '../practiceReads'
import {
  completedPractice,
  extendedPractice,
  initialView,
  openedState,
  pendingFor,
  reviewedCard,
  updatedCard,
  type PendingCompletion,
  type PendingExtra,
} from '../practiceReducer'
import type { Card, CompletionResult, ExtraResult, Outcome, PracticeState } from '../studyTypes'
import { useReviewedCards } from './useReviewedCards'

const changed = 'This card changed in another tab or a new day began.'
const practiceClosed = 'This Practice card changed in another tab or a new day began.'

// Daily, Extra and reconciliation use the page's language; a card's own token names its view.
export function usePractice(language: Ref<LearningLanguage>) {
  const view = ref(initialView())
  const busy = ref(false)
  const actionPending = ref(false)
  const cardBusy = computed(() => busy.value || actionPending.value)
  const error = ref('')
  const pending = ref<PendingCompletion | null>(null)
  const pendingExtra = ref<PendingExtra | null>(null)
  let lessonId: string | null = null
  // Each open or close starts a new epoch; results from an earlier one never load a card.
  let epoch = 0
  const { reviewedCards, gradingSkipped, gradeSkipped } = useReviewedCards({
    view,
    busy,
    error,
    epoch: () => epoch,
  })

  function nextEpoch() {
    actionPending.value = false
    return ++epoch
  }

  async function load(path: string, body: object): Promise<boolean> {
    const mine = nextEpoch()
    busy.value = true
    error.value = ''
    // Another open abandons a failed Extra press, so its Retry cannot apply much later.
    pendingExtra.value = null
    try {
      const state = await postPractice<PracticeState>(path, body)
      if (mine !== epoch) return false
      view.value = openedState(state)
      reviewedCards.value = []
      pending.value = null
      return state.card !== null
    } catch (cause) {
      if (mine === epoch) error.value = String(cause)
      return false
    } finally {
      busy.value = false
    }
  }

  function openDaily(lesson: string | null = lessonId) {
    lessonId = lesson
    return load('daily', { language: language.value, lesson_id: lesson })
  }

  const openPhrase = (phraseId: string) => load('phrase', { phrase_id: phraseId })

  // Reconciliation only reads, so it cannot close another tab's view; Daily makes any change.
  async function reconcile(): Promise<boolean | null> {
    const mine = epoch
    busy.value = true
    try {
      const state = await api<PracticeState>(`/practice/current?language=${language.value}`)
      if (mine !== epoch) return null
      view.value = openedState(state)
      pending.value = null
      return state.card !== null
    } catch (cause) {
      if (mine === epoch) error.value = String(cause)
      return null
    } finally {
      busy.value = false
    }
  }

  // Practice never falls back to Daily; closing its card returns to the phrase's details.
  async function resync(conflict: boolean, acknowledged = ''): Promise<boolean> {
    if (conflict) reviewedCards.value = []
    if (view.value.card?.mode === 'practice') {
      view.value = initialView()
      pending.value = null
      error.value = conflict ? practiceClosed : ''
      return false
    }
    const mine = epoch
    const found = await reconcile()
    if (mine !== epoch || found === null) return false
    if (conflict) error.value = found ? `${changed} Showing the current card.` : changed
    else if (!found) view.value = { ...view.value, message: acknowledged }
    return found
  }

  async function sendExtra(request: PendingExtra): Promise<boolean> {
    const mine = nextEpoch()
    busy.value = true
    error.value = ''
    try {
      const result = await postPractice<ExtraResult>('extra', request)
      if (mine !== epoch) return false
      const step = extendedPractice(view.value, result)
      reviewedCards.value = []
      pendingExtra.value = null
      busy.value = false
      if (step.reconcile) return await resync(false, 'Extra was saved. Press Start to continue.')
      view.value = step.view
      return step.view.card !== null
    } catch (cause) {
      if (mine !== epoch) return false
      if (cause instanceof ApiError && cause.status < 500) pendingExtra.value = null
      error.value = pendingExtra.value
        ? `${String(cause)} Extra was not confirmed; retry it.`
        : String(cause)
      return false
    } finally {
      busy.value = false
    }
  }

  async function openExtra(lesson: string | null): Promise<boolean> {
    if (busy.value) return false
    lessonId = lesson
    // Every deliberate press gets its own operation ID; only Retry reuses one.
    pendingExtra.value = {
      operation_id: crypto.randomUUID(),
      language: language.value,
      lesson_id: lesson,
    }
    return sendExtra(pendingExtra.value)
  }

  async function retryExtra(): Promise<boolean> {
    return pendingExtra.value && !busy.value ? sendExtra(pendingExtra.value) : false
  }

  async function reveal(details = false) {
    const card = view.value.card
    if (!card || cardBusy.value) return
    const mine = epoch
    actionPending.value = true
    error.value = ''
    try {
      const updated = await postPractice<Card>('reveal', {
        view_token: card.view_token,
        phrase_id: card.phrase_id,
      })
      if (mine !== epoch) return
      const next = updatedCard(view.value, updated, details || undefined)
      if (next === view.value) return
      view.value = next
      return updated
    } catch (cause) {
      if (mine !== epoch) return
      if (cause instanceof ApiError && cause.status === 409) await resync(true)
      else error.value = String(cause)
    } finally {
      if (mine === epoch) actionPending.value = false
    }
  }

  async function send(request: PendingCompletion) {
    const mine = epoch
    busy.value = true
    error.value = ''
    try {
      const result = await postPractice<CompletionResult>('complete', request, ({ counts }) =>
        keepCounts(counts),
      )
      // The server kept this completion; a card the learner already left stays closed.
      if (mine !== epoch) return
      const completed = view.value
      const step = completedPractice(completed, request, result)
      pending.value = null
      busy.value = false
      if (step.reconcile) {
        // Practice is no regular view to reconcile with; its phrase opens at the step reached.
        if (request.outcome === 'continued' && completed.card?.mode === 'practice')
          return void (await openPhrase(request.phrase_id))
        await resync(false, 'Your answer was saved. Press Start to continue.')
      } else view.value = step.view
      const next = view.value.card
      if (mine !== epoch || !next || next.view_token === completed.card?.view_token) return
      const reviewed = reviewedCard(completed, request, result)
      if (reviewed) reviewedCards.value.push(reviewed)
    } catch (cause) {
      if (mine !== epoch) return
      if (cause instanceof ApiError && cause.status === 409) {
        pending.value = null
        busy.value = false
        await resync(true)
      } else error.value = `${String(cause)} The card is unchanged; retry to save it.`
    } finally {
      busy.value = false
    }
  }

  // A failed Extra press belongs to its language; another language's page cannot retry it.
  function forgetExtra() {
    pendingExtra.value = null
    error.value = ''
  }

  function closeCard() {
    nextEpoch()
    gradingSkipped.value = false
    view.value = initialView()
    reviewedCards.value = []
    pending.value = null
  }

  async function complete(outcome: Outcome) {
    if (busy.value || !view.value.card) return
    pending.value = pendingFor(view.value, outcome, crypto.randomUUID())
    await send(pending.value)
  }

  async function retry() {
    if (pending.value && !busy.value) await send(pending.value)
  }

  return {
    view,
    reviewedCards,
    busy,
    cardBusy,
    gradingSkipped,
    error,
    pending,
    pendingExtra,
    openDaily,
    openExtra,
    retryExtra,
    openPhrase,
    reveal,
    toggleDetails: () => (view.value = { ...view.value, detailsOpen: !view.value.detailsOpen }),
    closeCard,
    forgetExtra,
    complete,
    gradeSkipped,
    retry,
  }
}
