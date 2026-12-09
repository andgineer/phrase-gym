<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useLanguageLine } from '../composables/useLanguageLine'
import {
  languageName,
  shownLanguages,
  supportedLanguages,
  type LearningLanguage,
} from '../languages'

const props = defineProps<{ open: boolean }>()
const emit = defineEmits<{ close: [] }>()
const { busy, error, refresh, change } = useLanguageLine()
const dialog = ref<HTMLDialogElement | null>(null)
const confirming = ref<LearningLanguage | null>(null)
const lastShown = computed(() => shownLanguages.value.length === 1)
const isShown = (language: LearningLanguage) => shownLanguages.value.includes(language)
type LanguageUse = (typeof supportedLanguages.value)[number]
const usage = ({ phrase_count: phrases, waiting_requests: waiting }: LanguageUse) =>
  [
    phrases ? `${phrases} ${phrases === 1 ? 'phrase' : 'phrases'}` : 'No phrases',
    waiting ? `${waiting} waiting in Coach` : '',
  ]
    .filter(Boolean)
    .join(' · ')
const deletable = (item: LanguageUse) =>
  !item.phrase_count && !item.waiting_requests && !(lastShown.value && isShown(item.language))

watch(
  () => props.open,
  (open) => {
    if (!open) return dialog.value?.close()
    error.value = ''
    confirming.value = null
    dialog.value?.showModal()
    void refresh()
  },
)

async function remove(language: LearningLanguage) {
  if (await change(language, 'delete')) confirming.value = null
}
</script>

<template>
  <dialog
    ref="dialog"
    class="intake-dialog language-manager"
    aria-labelledby="language-manager-heading"
    @cancel="busy && $event.preventDefault()"
    @close="open && emit('close')"
  >
    <h2 id="language-manager-heading">Learning languages</h2>
    <p class="muted">
      Hiding keeps a language’s phrases, lessons and schedule. Only a language without phrases or
      requests waiting in Coach can be deleted.
    </p>
    <ul class="language-choices" aria-label="Learning languages">
      <li v-for="item in supportedLanguages" :key="item.language">
        <span>
          <strong>{{ item.name }}</strong>
          <span class="muted"> · {{ usage(item) }}</span>
        </span>
        <span class="language-choice-actions">
          <button
            v-if="isShown(item.language)"
            :disabled="busy || lastShown"
            @click="change(item.language, 'hide')"
          >
            Hide
          </button>
          <button v-else :disabled="busy" @click="change(item.language, 'show')">Add</button>
          <button
            class="danger"
            :disabled="busy || !deletable(item)"
            @click="confirming = item.language"
          >
            Delete…
          </button>
        </span>
      </li>
    </ul>
    <div v-if="confirming" class="language-delete" role="group" aria-label="Confirm deletion">
      <p>
        Delete {{ languageName(confirming) }}? Its empty lessons and practice state are removed. The
        streak, weekly target and Progress keep its practice.
      </p>
      <div class="actions">
        <button :disabled="busy" @click="confirming = null">Cancel</button>
        <button class="danger" :disabled="busy" @click="remove(confirming)">
          Delete permanently
        </button>
      </div>
    </div>
    <p v-if="error" role="alert" class="error">{{ error }}</p>
    <div class="actions">
      <button :disabled="busy" @click="dialog?.close()">Done</button>
    </div>
  </dialog>
</template>
