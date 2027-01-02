import { knownLibrary } from './libraryMark'

// Each topic names data that one kind of write can change; a write gives its topics a new stamp.
export type Topic = 'practice' | 'facts' | 'lessons' | 'coach' | 'settings'
export const everyTopic: readonly Topic[] = ['practice', 'facts', 'lessons', 'coach', 'settings']

const topicPrefix = 'phrase-gym:topic:'

// What a read was made under: its topics' stamps and the library epoch.
export type Stamps = { topics: Partial<Record<Topic, string>>; epoch: string | null }

function stamp(topic: Topic) {
  return localStorage.getItem(topicPrefix + topic) ?? ''
}

// A read without topics is fixed in the application, so no change to the library concerns it.
export function stampsOf(topics: readonly Topic[]): Stamps {
  return {
    topics: Object.fromEntries(topics.map((topic) => [topic, stamp(topic)])),
    epoch: topics.length ? knownLibrary().epoch : null,
  }
}

export function sameStamps({ topics, epoch }: Stamps) {
  return (
    (epoch === null || epoch === knownLibrary().epoch) &&
    Object.entries(topics).every(([topic, value]) => value === stamp(topic as Topic))
  )
}

export function invalidate(topics: readonly Topic[] = everyTopic) {
  for (const topic of topics) localStorage.setItem(topicPrefix + topic, crypto.randomUUID())
}

const practiceWrites: Record<string, readonly Topic[]> = {
  '/practice/reveal': [],
  '/practice/complete': ['practice', 'facts'],
  '/practice/grade-skipped': ['practice', 'facts'],
}

export function topicsWrittenBy(path: string): readonly Topic[] {
  if (path.startsWith('/practice/')) return practiceWrites[path] ?? ['practice']
  if (path === '/recordings' || path.endsWith('/notice')) return ['facts']
  if (path.startsWith('/settings')) return ['settings']
  if (path.startsWith('/coach/')) return ['coach', 'lessons']
  return everyTopic
}
