import type {
  Card,
  CompletionResult,
  ExtraResult,
  Outcome,
  PracticeState,
  Progress,
  ReviewedCard,
} from './studyTypes'
import type { LearningLanguage } from './languages'

export type PracticeView = {
  card: Card | null
  progress: Progress | null
  message: string
  detailsOpen: boolean
}
export type PendingExtra = {
  operation_id: string
  language: LearningLanguage
  lesson_id: string | null
}
export type PendingCompletion = {
  completion_id: string
  view_token: string
  phrase_id: string
  outcome: Outcome
}

export const initialView = (): PracticeView => ({
  card: null,
  progress: null,
  message: '',
  detailsOpen: false,
})

export function openedState(state: PracticeState): PracticeView {
  return {
    card: state.card,
    progress: state.progress,
    message: state.message ?? '',
    detailsOpen: false,
  }
}

// A late response for a superseded appearance must not replace the current card.
export function updatedCard(view: PracticeView, card: Card, detailsOpen?: boolean): PracticeView {
  if (view.card?.view_token !== card.view_token) return view
  return { ...view, card, detailsOpen: detailsOpen ?? view.detailsOpen }
}

export function pendingFor(view: PracticeView, outcome: Outcome, id: string): PendingCompletion {
  if (!view.card) throw new Error('No practice card is open')
  return {
    completion_id: id,
    view_token: view.card.view_token,
    phrase_id: view.card.phrase_id,
    outcome,
  }
}

export type CompletionStep = { view: PracticeView; reconcile: boolean }

// A replayed or out-of-date acknowledgement is reconciled with the server's current view.
export function completedPractice(
  view: PracticeView,
  pending: PendingCompletion,
  result: CompletionResult,
): CompletionStep {
  if (
    result.replayed ||
    !result.state ||
    result.receipt.completion_id !== pending.completion_id ||
    view.card?.view_token !== pending.view_token
  )
    return { view, reconcile: true }
  return { view: openedState(result.state), reconcile: false }
}

// A finished card with its answer stays available to look back at; a stale result adds none.
export function reviewedCard(
  view: PracticeView,
  pending: PendingCompletion,
  { receipt }: CompletionResult,
): ReviewedCard | null {
  const outcome = receipt.skipped ? 'skipped' : (receipt.rating ?? pending.outcome)
  if (
    !view.card?.answer ||
    view.card.view_token !== pending.view_token ||
    receipt.completion_id !== pending.completion_id
  )
    return null
  return {
    card: view.card,
    progress: view.progress,
    outcome,
    completionId: pending.completion_id,
  }
}

// A replayed Extra only acknowledges that press; the current view may have moved on since.
export function extendedPractice(view: PracticeView, result: ExtraResult): CompletionStep {
  if (result.replayed || !result.state) return { view, reconcile: true }
  return { view: openedState(result.state), reconcile: false }
}

export function progressLine(card: Card, progress: Progress | null): string {
  const mode = { daily: '', extra: 'Extra', practice: 'Practice' }[card.mode]
  if (!progress || card.mode === 'practice') return mode
  return card.kind === 'recall'
    ? `${mode ? `${mode} · ` : ''}${progress.due_completed + 1} / ${progress.due_allowance} due`
    : `${mode ? `${mode} · ` : ''}${progress.new_completed + 1} / ${progress.new_allowance} new`
}
