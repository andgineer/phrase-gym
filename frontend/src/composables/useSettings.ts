import { computed, ref, shallowRef } from 'vue'
import { api } from '../api'
import { cachedRead } from '../readCache'
import type { components } from '../api.generated'

type Settings = components['schemas']['Settings']
type SettingsChange = components['schemas']['SettingsChange']

export function useSettings() {
  const autoplayReference = ref(false)
  const pendingSave = shallowRef<Promise<Settings> | null>(null)
  const savingSettings = computed(() => pendingSave.value !== null)

  async function loadSettings() {
    // A reopened editor needs a fresh draft after any save from the previous mount.
    await pendingSave.value?.catch(() => null)
    return cachedRead<Settings>('/settings', ['settings'])
  }

  async function loadPreferences() {
    const settings = await loadSettings().catch(() => null)
    autoplayReference.value = settings?.autoplay_reference_on_reveal ?? false
  }

  async function saveSettings(changes: SettingsChange) {
    // A closed editor may still be sending its last change.
    while (pendingSave.value) await pendingSave.value.catch(() => null)
    const request = api<Settings>('/settings', { method: 'PATCH', body: JSON.stringify(changes) })
    pendingSave.value = request
    try {
      const saved = await request
      autoplayReference.value = saved.autoplay_reference_on_reveal
      return saved
    } finally {
      pendingSave.value = null
    }
  }

  return { autoplayReference, loadSettings, loadPreferences, saveSettings, savingSettings }
}
