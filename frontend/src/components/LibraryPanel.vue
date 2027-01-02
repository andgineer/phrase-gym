<script setup lang="ts">
import { ref } from 'vue'
import { api, ApiError } from '../api'
import { fileCleanup } from '../cleanupStatus'
import { forgetReferences } from '../referenceAudio'
import { announceDeletion, useDeletionRefresh } from '../libraryDeletion'
import type { DeletionTarget, LessonDeletionPreview, LessonDeletionResult } from '../libraryTypes'
import LessonDeleteDialog from './LessonDeleteDialog.vue'
import LessonPicker from './LessonPicker.vue'
import DeleteDialog from './DeleteDialog.vue'
import PhraseDetails from './PhraseDetails.vue'
import PhraseFinder from './PhraseFinder.vue'
import type { LearningLanguage } from '../languages'

const props = defineProps<{
  language: LearningLanguage
  disabled: boolean
  play: (url: string) => Promise<void>
  playReference: (url: string) => Promise<void>
  stopPlayback: () => void
}>()
const emit = defineEmits<{
  practice: [phraseId: string]
  coach: [text: string]
  deleted: [phraseIds: string[]]
}>()
const lessonId = defineModel<string>('lessonId', { default: '' })
const picker = ref<InstanceType<typeof LessonPicker> | null>(null)
const opened = defineModel<string | null>('opened', { default: null })
const query = ref('')
const pendingDelete = ref<DeletionTarget | null>(null)
const notice = ref('')
const lessonPreview = ref<LessonDeletionPreview | null>(null)
const deletionLesson = ref('')
const lessonError = ref('')
const deletingLesson = ref(false)
const finder = ref<InstanceType<typeof PhraseFinder> | null>(null)

function open(phraseId: string | null) {
  notice.value = ''
  opened.value = phraseId
}

function refreshList() {
  void picker.value?.reload()
  void finder.value?.reload()
}

function deleted(text: string) {
  const target = pendingDelete.value
  pendingDelete.value = null
  props.stopPlayback()
  open(null)
  if (target) emit('deleted', [target.id])
  notice.value = `Deleted “${text}”.`
}

async function deleteLesson(confirmation?: string) {
  const id = confirmation ? deletionLesson.value : lessonId.value
  if (!id || deletingLesson.value || (!confirmation && picker.value?.loading)) return
  deletingLesson.value = true
  deletionLesson.value = id
  lessonError.value = ''
  try {
    const result = await api<LessonDeletionPreview | LessonDeletionResult>(
      `/lessons/${encodeURIComponent(id)}`,
      { method: 'DELETE', body: JSON.stringify({ confirmation }) },
    )
    if (result.outcome === 'confirm') {
      lessonPreview.value = result
      return
    }
    lessonPreview.value = null
    if (lessonId.value === id) lessonId.value = ''
    props.stopPlayback()
    fileCleanup.set(result.cleanup)
    void forgetReferences(result.reference_urls)
    emit('deleted', result.phrase_ids)
    announceDeletion()
    notice.value = `Deleted lesson “${result.title}”.`
  } catch (cause) {
    lessonError.value = cause instanceof Error ? cause.message : String(cause)
    if (cause instanceof ApiError && cause.status === 404) {
      lessonPreview.value = null
      if (lessonId.value === id) lessonId.value = ''
      refreshList()
    }
  } finally {
    deletingLesson.value = false
  }
}

useDeletionRefresh(() => void finder.value?.reload())
</script>

<template>
  <PhraseDetails
    v-if="opened"
    :key="opened"
    :phrase-id="opened"
    :language="language"
    :disabled="disabled"
    :play="play"
    :play-reference="playReference"
    @back="open(null)"
    @remove="pendingDelete = $event"
    @practice="emit('practice', $event)"
    @moved="refreshList"
  />
  <section v-show="!opened" class="card library" aria-label="Library">
    <p v-if="notice" role="status" class="success">{{ notice }}</p>
    <PhraseFinder
      ref="finder"
      v-model:query="query"
      :language="language"
      :lesson-id="lessonId"
      :disabled="disabled"
      @open="open"
      @coach="emit('coach', $event)"
    >
      <template #lesson>
        <LessonPicker ref="picker" v-model="lessonId" :language="language" compact />
        <button
          v-if="lessonId"
          class="quiet danger"
          :disabled="deletingLesson || picker?.loading"
          @click="deleteLesson()"
        >
          Delete lesson
        </button>
        <p v-if="lessonError && !lessonPreview" class="error" role="alert">{{ lessonError }}</p>
      </template>
    </PhraseFinder>
  </section>
  <LessonDeleteDialog
    :preview="lessonPreview"
    :deleting="deletingLesson"
    :error="lessonError"
    @confirm="deleteLesson"
    @cancel="lessonPreview = null"
  />
  <DeleteDialog :target="pendingDelete" @cancel="pendingDelete = null" @deleted="deleted" />
</template>
