<script setup lang="ts">
import { computed } from 'vue'
import type { components } from '../api.generated'
import SettingsSection from './SettingsSection.vue'

const props = defineProps<{ settings: components['schemas']['Settings'] }>()
const targetChoices = [1, 2, 3, 4, 5, 6]
// Removing the target also lifts a pause, so a later choice starts active.
const weeklyTarget = computed({
  get: () => props.settings.weekly_target ?? null,
  set: (target: number | null) => {
    props.settings.weekly_target = target
    if (target === null) props.settings.weekly_target_paused = false
  },
})
</script>

<template>
  <SettingsSection
    title="Daily practice"
    description="How many phrases you see each day, your weekly goal, and what plays on the card."
  >
    <div class="settings-pair">
      <label
        >Due phrases per day
        <input
          v-model.lazy.number="props.settings.daily_due_limit"
          type="number"
          min="0"
          inputmode="numeric"
      /></label>
      <label
        >New phrases per day
        <input
          v-model.lazy.number="props.settings.daily_new_limit"
          type="number"
          min="0"
          inputmode="numeric"
      /></label>
    </div>
    <label
      >Learning timezone
      <input
        v-model.lazy.trim="props.settings.learning_timezone"
        type="text"
        aria-label="Learning timezone"
    /></label>
    <hr class="settings-divider" />
    <fieldset class="settings-group">
      <legend>Weekly target</legend>
      <label
        >Practice days per week
        <select v-model="weeklyTarget">
          <option :value="null">No target</option>
          <option v-for="days in targetChoices" :key="days" :value="days">{{ days }}</option>
        </select></label
      >
      <label v-if="settings.weekly_target !== null" class="settings-option">
        <input v-model="props.settings.weekly_target_paused" type="checkbox" />
        <span>Pause weekly target</span>
      </label>
      <p class="muted">Any rating counts the day. A missed day or week owes nothing.</p>
    </fieldset>
    <hr class="settings-divider" />
    <div class="settings-group">
      <label class="settings-option">
        <input
          v-model="props.settings.autoplay_reference_on_reveal"
          type="checkbox"
          aria-describedby="reveal-playback-help"
        />
        <span>Play reference on Reveal</span>
      </label>
      <p id="reveal-playback-help" class="muted">
        When enabled, only your take plays after recording.
      </p>
    </div>
  </SettingsSection>
</template>
