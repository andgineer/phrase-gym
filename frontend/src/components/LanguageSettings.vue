<script setup lang="ts">
import { computed, onMounted, ref, useId } from 'vue'
import type { components } from '../api.generated'
import { useLanguageLine } from '../composables/useLanguageLine'
import {
  languageCatalog,
  languageName,
  listedLanguages,
  shownLanguages,
  type LearningLanguage,
} from '../languages'
import SettingsSection from './SettingsSection.vue'

// The native language and translation choices belong to the Settings draft, which saves each change.
const props = defineProps<{ settings: components['schemas']['Settings'] }>()
const learningId = useId()
const { busy, error, refresh, change } = useLanguageLine()
const confirming = ref<LearningLanguage | null>(null)
const adding = ref('')
const lastShown = computed(() => shownLanguages.value.length === 1)
const addable = computed(() =>
  languageCatalog.value.filter(
    (item) => !listedLanguages.value.some((listed) => listed.language === item.language),
  ),
)
const isShown = (language: LearningLanguage) => shownLanguages.value.includes(language)
type LanguageUse = (typeof listedLanguages.value)[number]
const usage = ({ phrase_count: phrases, waiting_requests: waiting }: LanguageUse) =>
  [
    phrases ? `${phrases} ${phrases === 1 ? 'phrase' : 'phrases'}` : 'No phrases',
    waiting ? `${waiting} waiting in Coach` : '',
  ]
    .filter(Boolean)
    .join(' · ')
const deletable = (item: LanguageUse) =>
  !item.phrase_count && !item.waiting_requests && !(lastShown.value && isShown(item.language))

onMounted(refresh)

async function add() {
  const language = adding.value
  adding.value = ''
  if (language) await change(language, 'show')
}

async function remove(language: LearningLanguage) {
  if (await change(language, 'delete')) confirming.value = null
}
</script>

<template>
  <SettingsSection
    title="Languages"
    description="The language Coach explains in, and the languages you practise."
  >
    <label
      >I speak
      <select v-model="props.settings.native_language">
        <option value="ru">Russian</option>
        <option value="en">English</option>
      </select></label
    >
    <div class="settings-group">
      <span :id="learningId" class="settings-sublabel">I'm learning</span>
      <div class="language-box" role="group" :aria-labelledby="learningId">
        <ul class="language-choices" aria-label="Learning languages">
          <li v-for="item in listedLanguages" :key="item.language">
            <span class="language-name">
              <strong>{{ item.name }}</strong>
              <span v-if="!isShown(item.language)" class="language-hidden">Hidden</span>
              <span class="muted language-usage">{{ usage(item) }}</span>
            </span>
            <span class="language-choice-actions">
              <button
                v-if="isShown(item.language)"
                :disabled="busy || lastShown"
                @click="change(item.language, 'hide')"
              >
                Hide
              </button>
              <button v-else :disabled="busy" @click="change(item.language, 'show')">Show</button>
              <button
                class="danger"
                :disabled="busy || !deletable(item)"
                @click="confirming = item.language"
              >
                Delete…
              </button>
            </span>
            <label v-if="item.language !== settings.native_language" class="settings-option">
              <input v-model="props.settings.translation[item.language]" type="checkbox" />
              <span>Help in {{ languageName(settings.native_language) }}</span>
            </label>
          </li>
        </ul>
        <div class="language-add">
          <span class="language-add-icon" aria-hidden="true">+</span>
          <select v-model="adding" aria-label="Add language" :disabled="busy" @change="add">
            <option value="" disabled>Add a language…</option>
            <option v-for="item in addable" :key="item.language" :value="item.language">
              {{ item.name }}
            </option>
          </select>
        </div>
      </div>
      <div v-if="confirming" class="language-delete" role="group" aria-label="Confirm deletion">
        <p>
          Delete {{ languageName(confirming) }}? Its empty lessons and practice state are removed.
          The streak, weekly target and Progress keep its practice.
        </p>
        <div class="actions">
          <button :disabled="busy" @click="confirming = null">Cancel</button>
          <button class="danger" :disabled="busy" @click="remove(confirming)">
            Delete permanently
          </button>
        </div>
      </div>
      <p class="muted">
        Hidden languages leave the language buttons but keep their phrases. Only a language with no
        phrases and nothing waiting in Coach can be deleted.
      </p>
      <p v-if="error" role="alert" class="error">{{ error }}</p>
    </div>
  </SettingsSection>
</template>
