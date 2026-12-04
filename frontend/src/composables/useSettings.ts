import { computed, ref, shallowRef } from 'vue'
import { api } from '../api'
import { cachedRead } from '../readCache'
import type { components } from '../api.generated'

type Settings = components['schemas']['Settings']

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

  async function saveSettings(draft: Settings) {
    if (pendingSave.value) return
    const request = api<Settings>('/settings', { method: 'PUT', body: JSON.stringify(draft) })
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
