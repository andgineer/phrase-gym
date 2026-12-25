import { api } from './api'

export function postPractice<T>(path: string, body: object) {
  return api<T>(`/practice/${path}`, { method: 'POST', body: JSON.stringify(body) })
}
