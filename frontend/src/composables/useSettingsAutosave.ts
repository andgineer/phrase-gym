import { ref, watch, type Ref } from 'vue'
import type { components } from '../api.generated'
import { changesFrom, withChanges, withoutChanges, type SettingsChange } from '../settingsChanges'

type Settings = components['schemas']['Settings']

export function useSettingsAutosave(
  settings: Ref<Settings | null>,
  saveSettings: (changes: SettingsChange) => Promise<Settings>,
) {
  const message = ref('')
  const failed = ref(false)
  let acknowledged: SettingsChange = {}
  let inFlight = false

  function loaded(value: Settings) {
    acknowledged = value
    settings.value = withChanges(value, null)
  }

  async function persist() {
    if (!settings.value || inFlight) return
    const changes = changesFrom(acknowledged, settings.value)
    if (!changes) return
    const sent = withChanges(settings.value, null)
    inFlight = true
    let newer: SettingsChange | null = null
    try {
      const answer = await saveSettings(changes)
      newer = changesFrom(sent, settings.value)
      acknowledged = answer
      settings.value = withChanges(answer, newer)
      message.value = 'Settings saved.'
      failed.value = false
    } catch (cause) {
      newer = changesFrom(sent, settings.value)
      // The server may have applied a save whose answer was lost, so the next one repeats it.
      acknowledged = withoutChanges(acknowledged, changes)
      message.value = String(cause)
      failed.value = true
    } finally {
      inFlight = false
    }
    if (newer) await persist()
  }

  watch(settings, () => void persist(), { deep: true })

  return { message, failed, loaded }
}
