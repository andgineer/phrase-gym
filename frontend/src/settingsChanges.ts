import type { components } from './api.generated'

type Settings = components['schemas']['Settings']
export type SettingsChange = components['schemas']['SettingsChange']

const differing = <T extends object>(draft: T, base: Partial<T> = {}) =>
  Object.fromEntries(
    Object.entries(draft).filter(([key, value]) => value !== base[key as keyof T]),
  ) as Partial<T>

const omitting = <T extends object>(base: T = {} as T, keys: object = {}) =>
  Object.fromEntries(Object.entries(base).filter(([key]) => !(key in keys))) as T

// Each language's translation choice changes on its own, like any other setting.
export function changesFrom(
  { translation: knownChoices, ...known }: SettingsChange,
  { translation, ...draft }: Settings,
): SettingsChange | null {
  const changes: SettingsChange = differing(draft, known)
  const choices = differing(translation, knownChoices)
  if (Object.keys(choices).length) changes.translation = choices as Settings['translation']
  return Object.keys(changes).length ? changes : null
}

export function withChanges(settings: Settings, changes: SettingsChange | null): Settings {
  const translation = { ...settings.translation, ...changes?.translation }
  return { ...settings, ...changes, translation }
}

export function withoutChanges(known: SettingsChange, changes: SettingsChange): SettingsChange {
  return {
    ...omitting(known, changes),
    translation: omitting(known.translation, changes.translation),
  }
}
