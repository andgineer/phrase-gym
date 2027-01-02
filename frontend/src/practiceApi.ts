import { api } from './api'

export function postPractice<T>(path: string, body: object, keep?: (answer: T) => void) {
  return api<T>(`/practice/${path}`, { method: 'POST', body: JSON.stringify(body) }, { keep })
}
