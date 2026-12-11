import { expect, it } from 'vitest'
import { nextTick, ref } from 'vue'
import type { components } from '../src/api.generated'
import { useSettingsAutosave } from '../src/composables/useSettingsAutosave'

type Settings = components['schemas']['Settings']

const base = { daily_due_limit: 20, daily_new_limit: 5 } as Settings
const settle = async () => {
  for (let step = 0; step < 5; step++) await nextTick()
}

function harness(answer: (draft: Settings) => Promise<Settings>) {
  const sent: Settings[] = []
  const settings = ref<Settings | null>(null)
  const autosave = useSettingsAutosave(settings, (draft) => {
    sent.push(draft)
    return answer(draft)
  })
  return { sent, settings, ...autosave }
}

it('loading saves nothing and each change saves the whole draft once', async () => {
  const { sent, settings, loaded, message } = harness(async (draft) => draft)
  loaded({ ...base })
  await settle()
  expect(sent).toEqual([])
  settings.value!.daily_new_limit = 2
  await settle()
  expect(sent).toEqual([{ ...base, daily_new_limit: 2 }])
  expect(message.value).toBe('Settings saved.')
})

it('a change during a save is saved after it with the newest draft', async () => {
  const holds: (() => void)[] = []
  const { sent, settings, loaded } = harness(
    (draft) => new Promise((resolve) => holds.push(() => resolve(draft))),
  )
  loaded({ ...base })
  settings.value!.daily_new_limit = 1
  await settle()
  settings.value!.daily_new_limit = 2
  await settle()
  settings.value!.daily_new_limit = 3
  await settle()
  expect(sent).toHaveLength(1)
  holds.shift()!()
  await settle()
  expect(sent.map((draft) => draft.daily_new_limit)).toEqual([1, 3])
  expect(settings.value!.daily_new_limit).toBe(3)
  holds.shift()!()
  await settle()
  expect(sent).toHaveLength(2)
})

it('a refused save keeps the draft and reports the error', async () => {
  const { sent, settings, loaded, message, failed } = harness(async () => {
    throw new Error('Daily limits cannot both be zero.')
  })
  loaded({ ...base })
  settings.value!.daily_due_limit = 0
  settings.value!.daily_new_limit = 0
  await settle()
  expect(sent).toHaveLength(1)
  expect(settings.value).toMatchObject({ daily_due_limit: 0, daily_new_limit: 0 })
  expect(message.value).toContain('cannot both be zero')
  expect(failed.value).toBe(true)
})
