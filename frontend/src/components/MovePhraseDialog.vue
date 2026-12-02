<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ApiError, api } from '../api'
import type { components } from '../api.generated'
import { useLessonOptions } from '../composables/useLessonOptions'
import type { LearningLanguage } from '../languages'

type PhraseMove = components['schemas']['PhraseMove']
const props = defineProps<{ phraseId: string; lessonId: string; language: LearningLanguage }>()
const emit = defineEmits<{ moved: []; cancel: [] }>()
const dialog = ref<HTMLDialogElement | null>(null)
const selected = ref('')
const busy = ref(false)
const error = ref('')
const { items, error: optionsError, reload } = useLessonOptions(props.language)
const options = computed(() => items.value?.filter((lesson) => lesson.id !== props.lessonId))
let moved = false

async function move() {
  if (busy.value || !selected.value) return
  busy.value = true
  error.value = ''
  try {
    await api<null>(`/phrases/${encodeURIComponent(props.phraseId)}/lesson`, {
      method: 'PATCH',
      body: JSON.stringify({ lesson_id: selected.value } satisfies PhraseMove),
    })
    moved = true
    dialog.value?.close()
    emit('moved')
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : String(cause)
    if (cause instanceof ApiError && cause.status === 404) {
      selected.value = ''
      void reload()
    }
  } finally {
    busy.value = false
  }
}

onMounted(() => {
  dialog.value?.showModal()
  void reload()
})
</script>

<template>
  <dialog
    ref="dialog"
    class="intake-dialog confirm-dialog"
    aria-labelledby="move-heading"
    @cancel="busy && $event.preventDefault()"
    @close="!moved && emit('cancel')"
  >
    <form @submit.prevent="move">
      <h2 id="move-heading">Move to another lesson</h2>
      <template v-if="options?.length">
        <label for="move-lesson">Lesson</label>
        <select id="move-lesson" v-model="selected" :disabled="busy">
          <option value="" disabled>Choose a lesson</option>
          <option v-for="lesson in options" :key="lesson.id" :value="lesson.id">
            {{ lesson.title }}{{ lesson.source_label ? ` · ${lesson.source_label}` : '' }}
          </option>
        </select>
      </template>
      <p v-else-if="options">There are no other lessons for this language.</p>
      <p v-if="optionsError" role="alert" class="error">
        {{ optionsError }} <button type="button" @click="reload">Retry loading lessons</button>
      </p>
      <p v-if="error" role="alert" class="error">{{ error }}</p>
      <div class="actions">
        <button type="button" :disabled="busy" @click="dialog?.close()">Cancel</button>
        <button type="submit" class="primary" :disabled="!selected || busy">Move</button>
      </div>
    </form>
  </dialog>
</template>
