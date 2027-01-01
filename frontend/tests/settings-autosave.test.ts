import { expect, it } from 'vitest'
import { nextTick, ref } from 'vue'
import type { components } from '../src/api.generated'
import { useSettingsAutosave } from '../src/composables/useSettingsAutosave'
import { withChanges, type SettingsChange } from '../src/settingsChanges'

type Settings = components['schemas']['Settings']

const base = {
  daily_due_limit: 20,
  daily_new_limit: 5,
  autoplay_reference_on_reveal: false,
  translation: { en: false, de: true },
} as unknown as Settings
const settle = async () => {
  for (let step = 0; step < 8; step++) await nextTick()
}

// A server another device can change too; a held save is applied when it is answered.
function harness({ held = false } = {}) {
  const sent: SettingsChange[] = []
  const answers: ((failure?: Error) => void)[] = []
  const server = { settings: base }
  const settings = ref<Settings | null>(null)
  const autosave = useSettingsAutosave(settings, (changes) => {
    sent.push(changes)
    return new Promise((resolve, reject) => {
      answers.push((failure) => {
        if (failure) return reject(failure)
        server.settings = withChanges(server.settings, changes)
        resolve(server.settings)
      })
      if (!held) answers.shift()!()
    })
  })
  autosave.loaded(base)
  return { sent, answers, server, settings, ...autosave }
}

it('loading saves nothing and each change sends only itself', async () => {
  const { sent, settings, message } = harness()
  await settle()
  expect(sent).toEqual([])
  settings.value!.daily_new_limit = 2
  await settle()
  settings.value!.translation.en = true
  await settle()
  expect(sent).toEqual([{ daily_new_limit: 2 }, { translation: { en: true } }])
  expect(message.value).toBe('Settings saved.')
})

it('an answer updates the fields without a newer edit and the rest is sent next', async () => {
  const { sent, answers, server, settings } = harness({ held: true })
  settings.value!.daily_new_limit = 1
  await settle()
  settings.value!.daily_new_limit = 2
  settings.value!.translation.de = false
  await settle()
  settings.value!.daily_new_limit = 3
  await settle()
  expect(sent).toEqual([{ daily_new_limit: 1 }])
  // Another device's changes reach this one with the answer.
  server.settings = withChanges(base, {
    daily_due_limit: 7,
    translation: { en: true },
  } as SettingsChange)
  answers.shift()!()
  await settle()
  expect(sent.slice(1)).toEqual([{ daily_new_limit: 3, translation: { de: false } }])
  answers.shift()!()
  await settle()
  expect(sent).toHaveLength(2)
  expect(settings.value).toEqual({
    ...base,
    daily_due_limit: 7,
    daily_new_limit: 3,
    translation: { en: true, de: false },
  })
})

it('a failed save keeps the edit and sends it with the next one', async () => {
  const { sent, answers, settings, message, failed } = harness({ held: true })
  settings.value!.daily_new_limit = 0
  await settle()
  answers.shift()!(new Error('Daily limits cannot both be zero.'))
  await settle()
  expect(sent).toHaveLength(1)
  expect(settings.value!.daily_new_limit).toBe(0)
  expect(message.value).toContain('cannot both be zero')
  expect(failed.value).toBe(true)
  settings.value!.daily_due_limit = 10
  await settle()
  expect(sent.slice(1)).toEqual([{ daily_new_limit: 0, daily_due_limit: 10 }])
})

it('an edit switched back after a lost answer is still sent', async () => {
  const { sent, answers, settings } = harness({ held: true })
  settings.value!.autoplay_reference_on_reveal = true
  await settle()
  answers.shift()!(new Error('Failed to fetch'))
  await settle()
  settings.value!.autoplay_reference_on_reveal = false
  await settle()
  expect(sent.slice(1)).toEqual([{ autoplay_reference_on_reveal: false }])
})
