<script setup lang="ts">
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
  </SettingsSection>
</template>
