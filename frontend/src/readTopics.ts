// Each topic names data that one kind of write can change; a write gives its topics a new stamp.
export type Topic = 'practice' | 'lessons' | 'coach' | 'settings'
export const everyTopic: readonly Topic[] = ['practice', 'lessons', 'coach', 'settings']

const topicPrefix = 'phrase-gym:topic:'

export type Stamps = Record<string, string>

function stamp(topic: Topic) {
  return localStorage.getItem(topicPrefix + topic) ?? ''
}

export function stampsOf(topics: readonly Topic[]): Stamps {
  return Object.fromEntries(topics.map((topic) => [topic, stamp(topic)]))
}

export function sameStamps(stamps: Stamps, topics: readonly Topic[]) {
  return topics.every((topic) => stamps[topic] === stamp(topic))
}

export function invalidate(topics: readonly Topic[] = everyTopic) {
  for (const topic of topics) localStorage.setItem(topicPrefix + topic, crypto.randomUUID())
}

export function topicsWrittenBy(path: string): readonly Topic[] {
  if (path.startsWith('/practice/') || path === '/recordings' || path.endsWith('/notice'))
    return ['practice']
  if (path.startsWith('/settings')) return ['settings']
  if (path.startsWith('/coach/')) return ['coach', 'lessons']
  return everyTopic
}
