<script setup lang="ts">
import type { components } from '../api.generated'
import SettingsSection from './SettingsSection.vue'

type Settings = components['schemas']['Settings']
type PaceChoice = components['schemas']['ReturnPaceChoice']
const props = defineProps<{ settings: Settings; paces: PaceChoice[] }>()
const paceNames: Record<Settings['return_pace'], string> = {
  often: 'Often',
  balanced: 'Balanced',
  rarely: 'Rarely',
}
const paceCosts: Partial<Record<Settings['return_pace'], string>> = {
  often: 'fewer slip',
  rarely: 'more slip',
}
const summary = (choice: PaceChoice) =>
  [
    `${choice.first_month_returns}× first month`,
    `${choice.first_year_returns}× first year`,
    paceCosts[choice.pace],
  ]
    .filter(Boolean)
    .join(' · ')
</script>

<template>
  <SettingsSection
    title="Spaced repetition"
    description="How far apart each phrase's returns are spaced. Daily practice sets how many you see; this sets when each one comes back."
  >
    <fieldset class="settings-group">
      <legend>How often a phrase you keep answering Good comes back</legend>
      <div class="pace-tiles">
        <label
          v-for="choice in paces"
          :key="choice.pace"
          class="pace-tile"
          :class="{ selected: settings.return_pace === choice.pace }"
        >
          <input
            v-model="props.settings.return_pace"
            type="radio"
            name="return-pace"
            :value="choice.pace"
          />
          <span
            ><strong>{{ paceNames[choice.pace] }}</strong>
            <small class="muted" :data-testid="`pace-${choice.pace}`">{{
              summary(choice)
            }}</small></span
          >
        </label>
      </div>
      <p class="muted">Again or Hard bring it back sooner; each button shows when.</p>
    </fieldset>
  </SettingsSection>
</template>
