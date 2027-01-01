<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import CoachInbox from './CoachInbox.vue'
import { useCoachInbox, type CoachOutcome } from '../composables/useCoachInbox'
import { coachText, useCoachSubmission } from '../composables/useCoachSubmission'
import { newLesson, useCoachDestination } from '../composables/useCoachDestination'
import type { LearningLanguage } from '../languages'

const props = defineProps<{ language: LearningLanguage; draft: string; replaces?: string }>()
const emit = defineEmits<{
  chooseLesson: [text: string, language: LearningLanguage, replaces: string]
}>()
const text = ref(props.draft)
// The failed request whose unchanged material the next send takes to another lesson.
const replacing = ref<{ requestId: string; text: string } | null>(null)
const replace = (requestId: string | undefined, material: string) =>
  (replacing.value = requestId ? { requestId, text: coachText(material) } : null)
replace(props.replaces, props.draft)
const {
  selected,
  name,
  destination,
  creating,
  items: lessons,
  error: lessonsError,
  reload,
  accepted,
} = useCoachDestination(props.language)
const lessonSelect = ref<HTMLSelectElement | null>(null)
const lessonName = ref<HTMLInputElement | null>(null)
const { sending, confirmation, error, unavailable, unanswered, submit, retry } = useCoachSubmission(
  props.language,
  accepted,
)
const inbox = useCoachInbox()
watch(
  () => props.draft,
  (draft) => {
    text.value = draft
    replace(props.replaces, draft)
  },
)

async function send() {
  if (!destination.value) return
  const replaces =
    replacing.value?.text === coachText(text.value) ? replacing.value.requestId : null
  const sent = text.value
  const saved = await submit(sent, destination.value, replaces)
  if (saved) settled(sent, replaces)
  else if (unavailable.value) await reload()
}

async function retrySending() {
  const repeated = await retry()
  if (repeated) settled(repeated.text, repeated.replaces ?? null)
}

// A draft edited while its send was unanswered stays for the learner, with its own replacement.
function settled(sent: string, replaces: string | null) {
  const unchanged = coachText(text.value) === coachText(sent)
  if (unchanged) text.value = ''
  if (unchanged || (replaces && replacing.value?.requestId === replaces)) replacing.value = null
  // The replaced failure leaves the inbox.
  if (replaces) void inbox.load()
}

async function chooseLesson(item: CoachOutcome) {
  if (item.learning_language !== props.language) {
    emit('chooseLesson', item.text, item.learning_language, item.request_id)
    return
  }
  text.value = item.text
  replace(item.request_id, item.text)
  await reload()
  await nextTick()
  if (lessonSelect.value) lessonSelect.value.focus()
  else lessonName.value?.focus()
}
function enter(event: KeyboardEvent) {
  if (event.isComposing) return
  event.preventDefault()
  void send()
}
</script>

<template>
  <form class="card coach-page" aria-label="Coach" @submit.prevent="send">
    <label for="coach-text">Phrase or word</label>
    <textarea
      id="coach-text"
      v-model="text"
      rows="4"
      aria-label="Phrase or word for Coach"
      maxlength="1000"
      autocomplete="off"
      enterkeyhint="send"
      @keydown.enter="enter"
    />
    <p class="muted">Add the sentence you met it in after the phrase, if you have it.</p>
    <template v-if="lessons">
      <label v-if="lessons.length" for="coach-lesson">Lesson</label>
      <select
        v-if="lessons.length"
        id="coach-lesson"
        ref="lessonSelect"
        v-model="selected"
        :disabled="sending"
      >
        <option v-for="lesson in lessons" :key="lesson.id" :value="lesson.id">
          {{ lesson.title }}{{ lesson.source_label ? ` · ${lesson.source_label}` : '' }}
        </option>
        <option :value="newLesson">Create new lesson…</option>
      </select>
      <template v-if="creating">
        <label for="coach-lesson-name">Lesson name</label>
        <input
          id="coach-lesson-name"
          ref="lessonName"
          v-model="name"
          maxlength="200"
          :disabled="sending"
        />
      </template>
    </template>
    <p v-if="lessonsError" role="alert" class="error">
      {{ lessonsError }} <button type="button" @click="reload">Retry loading lessons</button>
    </p>
    <button class="primary" type="submit" :disabled="!coachText(text) || !destination || sending">
      Send
    </button>
    <p v-if="confirmation" role="status" class="muted">{{ confirmation }}</p>
    <p v-if="error" role="alert" class="error">
      {{ error }}
      <button v-if="unanswered" type="button" :disabled="sending" @click="retrySending">
        Retry sending
      </button>
    </p>
  </form>
  <p class="muted">Coach prepares a card later and adds it to the selected lesson.</p>
  <CoachInbox
    :items="inbox.items.value"
    :busy="inbox.busy.value"
    :error="inbox.error.value"
    @dismiss="inbox.dismiss"
    @retry="inbox.retry"
    @choose-lesson="chooseLesson"
  />
</template>
