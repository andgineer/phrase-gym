import { ref, watch, type Ref } from 'vue'
import type { components } from '../api.generated'

type Settings = components['schemas']['Settings']

export function useSettingsAutosave(
  settings: Ref<Settings | null>,
  saveSettings: (draft: Settings) => Promise<Settings | undefined>,
) {
  const message = ref('')
  const failed = ref(false)
  let saved = ''
  let inFlight = false
  let queued = false

  function loaded(value: Settings) {
    saved = JSON.stringify(value)
    settings.value = value
  }

  async function persist() {
    if (!settings.value) return
    if (inFlight) {
      queued = true
      return
    }
    inFlight = true
    const sent = JSON.stringify(settings.value)
    try {
      const answer = await saveSettings(JSON.parse(sent) as Settings)
      if (answer) {
        saved = JSON.stringify(answer)
        message.value = 'Settings saved.'
        failed.value = false
        // A newer edit made during the request stays and is saved next.
        if (JSON.stringify(settings.value) === sent) settings.value = answer
      }
    } catch (cause) {
      message.value = String(cause)
      failed.value = true
    } finally {
      inFlight = false
      if (queued) {
        queued = false
        if (JSON.stringify(settings.value) !== saved) void persist()
      }
    }
  }

  watch(
    settings,
    (draft) => {
      if (draft && JSON.stringify(draft) !== saved) void persist()
    },
    { deep: true },
  )

  return { message, failed, loaded }
}
