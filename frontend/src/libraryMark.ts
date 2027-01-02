import { ref } from 'vue'

// The last state of the library this browser heard of; the epoch changes only when someone else
// changed it or another application version answered.
export type KnownLibrary = { mark: string; version: string; epoch: string }

const libraryKey = 'phrase-gym:library'
const browserKey = 'phrase-gym:browser'
const unknown: KnownLibrary = { mark: '', version: '', epoch: '' }

export function knownLibrary(): KnownLibrary {
  try {
    return JSON.parse(localStorage.getItem(libraryKey) ?? 'null') ?? unknown
  } catch {
    return unknown
  }
}

export const appVersion = ref(knownLibrary().version)

function remember(library: KnownLibrary) {
  localStorage.setItem(libraryKey, JSON.stringify(library))
  appVersion.value = library.version
}

function browserId() {
  const stored = localStorage.getItem(browserKey)
  if (stored) return stored
  const id = crypto.randomUUID()
  localStorage.setItem(browserKey, id)
  return id
}

export function markRequest(headers: Headers, sent: KnownLibrary) {
  headers.set('phrase-gym-browser', browserId())
  headers.set('phrase-gym-library', sent.mark)
}

// Returns the epoch that the answer's data belongs to. Answers can arrive out of order, so one
// that reports only this browser's own writes never moves the mark back.
export function noticeAnswer(headers: Headers, sent: KnownLibrary): string {
  const mark = headers.get('phrase-gym-library')
  const version = headers.get('phrase-gym-version')
  if (!mark || version === null) return sent.epoch
  const known = knownLibrary()
  if (mark === known.mark && version === known.version) return known.epoch
  if (headers.has('phrase-gym-changed-elsewhere') || version !== sent.version) {
    const epoch = crypto.randomUUID()
    remember({ mark, version, epoch })
    return epoch
  }
  if (known.mark === sent.mark) remember({ ...known, mark })
  return sent.epoch
}
