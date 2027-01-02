<script setup lang="ts">
import PhraseExplanation from './PhraseExplanation.vue'
import AudioIcon from './AudioIcon.vue'
import CardMenu from './CardMenu.vue'
import MovePhraseDialog from './MovePhraseDialog.vue'
import { onMounted, ref } from 'vue'
import { api } from '../api'
import type { DeletionTarget, PhraseDetails } from '../libraryTypes'
import SavedHistory from './SavedHistory.vue'
import type { LearningLanguage } from '../languages'

const props = defineProps<{
  phraseId: string
  language: LearningLanguage
  disabled: boolean
  play: (url: string) => Promise<void>
  playReference: (url: string) => Promise<void>
}>()
const emit = defineEmits<{
  back: []
  remove: [DeletionTarget]
  practice: [phraseId: string]
  moved: []
}>()
const phrase = ref<PhraseDetails | null>(null)
const explained = ref(false)
const error = ref('')
const moving = ref(false)

async function load() {
  try {
    phrase.value = await api<PhraseDetails>(`/phrases/${encodeURIComponent(props.phraseId)}`)
    error.value = ''
  } catch (cause) {
    error.value = String(cause)
  }
}
function moved() {
  moving.value = false
  void load()
  emit('moved')
}
onMounted(load)
</script>

<template>
  <section class="card phrase-details">
    <button class="quiet back" @click="emit('back')">← Back</button>
    <p v-if="error" role="alert" class="error">{{ error }}</p>
    <template v-if="phrase">
      <h1 :lang="language">{{ phrase.target }}</h1>
      <div class="row-actions">
        <CardMenu
          :disabled="disabled"
          :show-history="false"
          allow-move
          @move="moving = true"
          @remove="emit('remove', { id: phrase.id, text: phrase.target })"
        />
        <button class="primary" :disabled="disabled" @click="emit('practice', phrase.id)">
          Practice
        </button>
      </div>
      <div
        v-for="sentence in phrase.sentences"
        :key="sentence.id"
        class="sentence"
        role="group"
        :aria-label="sentence.text"
      >
        <p v-if="sentence.text !== phrase.target" :lang="language">{{ sentence.text }}</p>
        <div class="audio-controls">
          <button :disabled="disabled" @click="playReference(sentence.reference_url)">
            <AudioIcon name="reference" /> Ref
          </button>
          <SavedHistory :sentence-id="sentence.id" :disabled="disabled" :play="play" />
        </div>
      </div>
      <PhraseExplanation
        :explanation="phrase.explanation"
        :usage-contexts="phrase.usage_contexts"
        :detailed-explanation="phrase.detailed_explanation"
        :open="explained"
        @toggle="explained = !explained"
      />
      <p>
        Lesson: {{ phrase.lesson_title }}
        <template v-if="phrase.source_label">
          · Source:
          <a v-if="phrase.source_link" :href="phrase.source_link" rel="noopener noreferrer">{{
            phrase.source_label
          }}</a>
          <template v-else>{{ phrase.source_label }}</template>
        </template>
      </p>
      <p>{{ phrase.due_date ? `Next due: ${phrase.due_date}` : 'New: not rated yet' }}</p>
      <MovePhraseDialog
        v-if="moving"
        :phrase-id="phrase.id"
        :lesson-id="phrase.lesson_id"
        :language="language"
        @moved="moved"
        @cancel="moving = false"
      />
    </template>
  </section>
</template>
