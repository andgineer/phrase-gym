import type { components } from './api.generated'
import type { PracticeFacts } from './factsTypes'
import type { LearningLanguage } from './languages'
import { cachedRead, keepRead } from './readCache'
import type { Topic } from './readTopics'

export type PracticeToday = components['schemas']['PracticeToday']
type EntryCounts = components['schemas']['EntryCounts']

const todayTopics: readonly Topic[] = ['practice', 'lessons', 'coach', 'settings']
export const factsTopics: readonly Topic[] = ['facts', 'lessons', 'coach', 'settings']

function todayPath(language: LearningLanguage, lessonId: string | null) {
  const params = new URLSearchParams({ language })
  if (lessonId) params.set('lesson_id', lessonId)
  return `/practice/today?${params}`
}
const factsPath = (language: LearningLanguage) => `/practice/facts?language=${language}`
const freshUntil = (read: { fresh_until: string }) => Date.parse(read.fresh_until)

export const readToday = (language: LearningLanguage, lessonId: string) =>
  cachedRead<PracticeToday>(todayPath(language, lessonId), todayTopics, freshUntil)

export const readFacts = (language: LearningLanguage) =>
  cachedRead<PracticeFacts>(factsPath(language), factsTopics, freshUntil)

// A finished step answers with the counts it changed, so the entry does not ask for them.
export function keepCounts(counts: EntryCounts | null) {
  // Coach publishes on its own, so counts read during its work are not kept.
  if (!counts || counts.today.coach_pending) return
  const { language, lesson_id, today, facts } = counts
  keepRead(todayPath(language, lesson_id), todayTopics, today, freshUntil)
  keepRead(factsPath(language), factsTopics, facts, freshUntil)
}
