<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { cachedRead } from '../readCache'
import type { components } from '../api.generated'
import CoachSettings from './CoachSettings.vue'
import DailyPracticeSettings from './DailyPracticeSettings.vue'
import LanguageSettings from './LanguageSettings.vue'
import ReturnPaceSettings from './ReturnPaceSettings.vue'
import { useSettingsAutosave } from '../composables/useSettingsAutosave'

type Settings = components['schemas']['Settings']
type SettingsChange = components['schemas']['SettingsChange']
type PaceChoice = components['schemas']['ReturnPaceChoice']
const props = defineProps<{
  loadSettings: () => Promise<Settings>
  saveSettings: (changes: SettingsChange) => Promise<Settings>
  saving: boolean
}>()
const settings = ref<Settings | null>(null)
const paces = ref<PaceChoice[]>([])
const { message, failed, loaded } = useSettingsAutosave(settings, props.saveSettings)
onMounted(async () => {
  try {
    const [stored, choices] = await Promise.all([
      props.loadSettings(),
      cachedRead<PaceChoice[]>('/settings/return-paces', []),
    ])
    paces.value = choices
    loaded(stored)
  } catch (cause) {
    message.value = String(cause)
    failed.value = true
  }
})
</script>

<template>
  <div class="settings-page">
    <template v-if="settings">
      <LanguageSettings :settings="settings" />
      <DailyPracticeSettings :settings="settings" />
      <ReturnPaceSettings :settings="settings" :paces="paces" />
      <CoachSettings :settings="settings" />
    </template>
    <p v-if="saving" role="status">Saving settings…</p>
    <p v-else-if="message" role="status" :class="{ 'settings-error': failed }">{{ message }}</p>
  </div>
</template>
