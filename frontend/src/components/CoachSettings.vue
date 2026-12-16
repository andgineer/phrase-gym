<script setup lang="ts">
import { computed } from 'vue'
import type { components } from '../api.generated'
import SettingsSection from './SettingsSection.vue'

type Settings = components['schemas']['Settings']
const props = defineProps<{ settings: Settings }>()
const providerNames: Record<Settings['coach_provider'], string> = {
  autodetect: 'Autodetect',
  codex: 'Codex subscription',
  claude: 'Claude subscription',
  'gemini-free': 'Gemini free',
}
const englishVoice = computed({
  get: () => (props.settings.coach_speech_backend === 'piper' ? 'piper' : 'auto'),
  set: (backend: 'auto' | 'piper') => {
    props.settings.coach_speech_backend = backend
  },
})
</script>

<template>
  <SettingsSection title="Coach">
    <div class="settings-group">
      <label
        >Coach provider
        <select v-model="props.settings.coach_provider">
          <option v-for="(name, provider) in providerNames" :key="provider" :value="provider">
            {{ name }}
          </option>
        </select></label
      >
      <p class="muted">
        Autodetect tries your Codex subscription, then Claude, then Gemini free. A chosen
        subscription falls back to Gemini free while it is unavailable and stays chosen.
      </p>
    </div>
    <hr class="settings-divider" />
    <div class="settings-group">
      <label>
        English reference voice
        <select v-model="englishVoice">
          <option value="auto">Qwen</option>
          <option value="piper">Piper</option>
        </select>
      </label>
      <p v-if="settings.coach_speech_backend === 'qwen'" class="muted">
        Qwen is required for English. Other languages choose automatically.
      </p>
      <p v-else class="muted">
        Qwen uses Aiden for English on supported Macs; failures require Retry. Other languages
        choose automatically. Unsupported hosts use Piper.
      </p>
    </div>
  </SettingsSection>
</template>
