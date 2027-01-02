import { knownLibrary, markRequest, noticeAnswer } from './libraryMark'
import { everyTopic, invalidate, sameStamps, stampsOf, topicsWrittenBy } from './readTopics'

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message)
  }
}

type Hooks<T> = {
  // Receives the library epoch that the answer belongs to.
  answered?: (epoch: string) => void
  // Stores what a write's answer makes current, unless something else changed meanwhile.
  keep?: (answer: T) => void
}

export async function api<T>(path: string, init?: RequestInit, hooks: Hooks<T> = {}): Promise<T> {
  if ((init?.method ?? 'GET') === 'GET') return send<T>(path, init, hooks.answered)
  const topics = topicsWrittenBy(path)
  // Marking before and after keeps a read that overlapped the write from counting as fresh.
  invalidate(topics)
  const during = stampsOf(everyTopic)
  let answer: T
  let undisturbed = false
  try {
    answer = await send<T>(path, init)
    undisturbed = sameStamps(during)
  } finally {
    invalidate(topics)
  }
  if (undisturbed) hooks.keep?.(answer)
  return answer
}

async function send<T>(
  path: string,
  init?: RequestInit,
  answered?: (epoch: string) => void,
): Promise<T> {
  const headers = new Headers(init?.headers)
  if (init?.body) headers.set('content-type', 'application/json')
  const known = knownLibrary()
  markRequest(headers, known)
  const response = await fetch(`/api${path}`, { ...init, headers })
  const epoch = noticeAnswer(response.headers, known)
  answered?.(epoch)
  if (!response.ok) {
    const body = (await response.json().catch(() => ({}))) as { detail?: unknown }
    const detail = Array.isArray(body.detail)
      ? body.detail
          .map((item) => {
            const error = item as { loc?: Array<string | number>; msg?: string }
            return `${error.loc?.slice(1).join('.') ?? 'package'}: ${error.msg ?? 'invalid'}`
          })
          .join('\n')
      : String(body.detail ?? `Request failed (${response.status})`)
    throw new ApiError(detail, response.status)
  }
  return response.json() as Promise<T>
}
