<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { cachedRead } from '../readCache'
import type { components } from '../api.generated'
import { supportedLanguages } from '../languages'
import LanguageSettings from './LanguageSettings.vue'

type Settings = components['schemas']['Settings']
type PaceChoice = components['schemas']['ReturnPaceChoice']
const props = defineProps<{
  loadSettings: () => Promise<Settings>
  saveSettings: (draft: Settings) => Promise<Settings | undefined>
  saving: boolean
}>()
const paceNames: Record<Settings['return_pace'], string> = {
  often: 'Often',
  balanced: 'Balanced',
  rarely: 'Rarely',
}
const providerNames: Record<Settings['coach_provider'], string> = {
  autodetect: 'Autodetect',
  codex: 'Codex subscription',
  claude: 'Claude subscription',
  'gemini-free': 'Gemini free',
}
const paceCosts: Partial<Record<Settings['return_pace'], string>> = {
  often: 'fewer slip',
  rarely: 'more slip',
}
const settings = ref<Settings | null>(null)
const englishVoice = computed({
  get: () => (settings.value?.coach_speech_backend === 'piper' ? 'piper' : 'auto'),
  set: (backend: 'auto' | 'piper') => {
    if (settings.value) settings.value.coach_speech_backend = backend
  },
})
const targetChoices = [1, 2, 3, 4, 5, 6]
// Removing the target also lifts a pause, so a later choice starts active.
const weeklyTarget = computed({
  get: () => settings.value?.weekly_target ?? null,
  set: (target: number | null) => {
    if (!settings.value) return
    settings.value.weekly_target = target
    if (target === null) settings.value.weekly_target_paused = false
  },
})
const paces = ref<PaceChoice[]>([])
const message = ref('')
onMounted(async () => {
  try {
    ;[settings.value, paces.value] = await Promise.all([
      props.loadSettings(),
      cachedRead<PaceChoice[]>('/settings/return-paces', []),
    ])
  } catch (cause) {
    message.value = String(cause)
  }
})
const summary = (choice: PaceChoice) =>
  [
    `${choice.first_month_returns}× first month`,
    `${choice.first_year_returns}× first year`,
    paceCosts[choice.pace],
  ]
    .filter(Boolean)
    .join(' · ')
async function save() {
  if (!settings.value) return
  try {
    const saved = await props.saveSettings(settings.value)
    if (!saved) return
    settings.value = saved
    message.value = 'Settings saved. Existing phrases keep their prepared language.'
  } catch (cause) {
    message.value = String(cause)
  }
}
</script>

<template>
  <section class="card history">
    <template v-if="settings">
      <LanguageSettings />
      <label
        >Native language
        <select v-model="settings.native_language">
          <option value="ru">Russian</option>
          <option value="en">English</option>
        </select></label
      >
      <label
        >Learning timezone
        <input v-model="settings.learning_timezone" type="text" aria-label="Learning timezone"
      /></label>
      <label
        >Due phrases per day
        <input v-model.number="settings.daily_due_limit" type="number" min="0" inputmode="numeric"
      /></label>
      <label
        >New phrases per day
        <input v-model.number="settings.daily_new_limit" type="number" min="0" inputmode="numeric"
      /></label>
      <fieldset class="settings-group">
        <legend>How often a phrase you keep answering Good comes back</legend>
        <label v-for="choice in paces" :key="choice.pace" class="settings-option">
          <input v-model="settings.return_pace" type="radio" :value="choice.pace" />
          <span
            >{{ paceNames[choice.pace] }}
            <small class="muted" :data-testid="`pace-${choice.pace}`">{{
              summary(choice)
            }}</small></span
          >
        </label>
        <p class="muted">Again or Hard bring it back sooner; each button shows when.</p>
      </fieldset>
      <div class="settings-group">
        <label class="settings-option">
          <input
            v-model="settings.autoplay_reference_on_reveal"
            type="checkbox"
            aria-describedby="reveal-playback-help"
          />
          <span>Play reference on Reveal</span>
        </label>
        <p id="reveal-playback-help" class="muted">
          When enabled, only your take plays after recording.
        </p>
      </div>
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
          <input v-model="settings.weekly_target_paused" type="checkbox" />
          <span>Pause weekly target</span>
        </label>
        <p class="muted">Any rating counts the day. A missed day or week owes nothing.</p>
      </fieldset>
      <fieldset class="settings-group">
        <legend>Translation in native language</legend>
        <label v-for="item in supportedLanguages" :key="item.language" class="settings-option">
          <input v-model="settings.translation[item.language]" type="checkbox" />
          <span>{{ item.name }}</span>
        </label>
        <p class="muted">
          On: cue glosses and short help use your native language. Off: they stay in the language
          you learn. Longer explanations always use your native language.
        </p>
      </fieldset>
      <fieldset class="settings-group">
        <legend>Coach provider</legend>
        <select v-model="settings.coach_provider" aria-label="Coach provider">
          <option v-for="(name, provider) in providerNames" :key="provider" :value="provider">
            {{ name }}
          </option>
        </select>
        <p class="muted">
          Autodetect tries your Codex subscription, then Claude, then Gemini free. A chosen
          subscription falls back to Gemini free while it is unavailable and stays chosen.
        </p>
      </fieldset>
      <fieldset class="settings-group">
        <legend>Coach speech</legend>
        <label>
          English reference voice
          <select v-model="englishVoice">
            <option value="auto">Qwen</option>
            <option value="piper">Piper</option>
          </select>
        </label>
        <p v-if="settings.coach_speech_backend === 'qwen'" class="muted">
          Qwen is required for English. German uses Piper.
        </p>
        <p v-else class="muted">
          Qwen uses Aiden on supported Macs and switches to Piper if needed. German uses Piper.
        </p>
      </fieldset>
      <button :disabled="saving" @click="save">Save settings</button>
    </template>
    <p v-if="saving" role="status">Saving settings…</p>
    <p v-else-if="message" role="status">{{ message }}</p>
  </section>
</template>
