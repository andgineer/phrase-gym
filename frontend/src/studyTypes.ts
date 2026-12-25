import type { components } from './api.generated'

export type Recording = components['schemas']['SavedRecording']
export type Card = components['schemas']['PracticeCard']
export type TextPart = components['schemas']['TextPart']
export type Rating = keyof components['schemas']['RatingReturnDays']
export type PracticeState = components['schemas']['PracticeState']
export type Progress = components['schemas']['PracticeProgress']
export type GradeSkippedResult = components['schemas']['GradeSkippedResult']
export type CompletionResult = components['schemas']['CompletionResult']
export type Outcome = components['schemas']['CompletionRequest']['outcome']
export type ReviewedCard = {
  card: Card
  progress: Progress | null
  outcome: Outcome
  completionId: string
}
export type RecordingPage = components['schemas']['RecordingPage']
export type ExtraResult = components['schemas']['ExtraResult']
