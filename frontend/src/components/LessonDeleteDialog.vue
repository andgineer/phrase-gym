<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import type { LessonDeletionPreview } from '../libraryTypes'
import { languageName } from '../languages'

const props = defineProps<{
  preview: LessonDeletionPreview | null
  deleting: boolean
  error: string
}>()
const emit = defineEmits<{ confirm: [confirmation: string]; cancel: [] }>()
const dialog = ref<HTMLDialogElement | null>(null)
const cancelButton = ref<HTMLButtonElement | null>(null)
const count = computed(() => props.preview?.counts.reduce((total, item) => total + item.count, 0))
watch(
  () => props.preview,
  async (preview) => {
    if (!preview) return dialog.value?.close()
    if (!dialog.value?.open) dialog.value?.showModal()
    await nextTick()
    cancelButton.value?.focus()
  },
)
</script>

<template>
  <dialog
    ref="dialog"
    class="intake-dialog confirm-dialog"
    aria-labelledby="delete-lesson-heading"
    @cancel="deleting && $event.preventDefault()"
    @close="preview && emit('cancel')"
  >
    <template v-if="preview">
      <h2 id="delete-lesson-heading">Delete lesson “{{ preview.title }}”?</h2>
      <p>
        This permanently removes {{ count }} {{ count === 1 ? 'phrase' : 'phrases' }} and their
        saved recordings.
      </p>
      <ul v-if="preview.counts.length > 1" aria-label="Phrases by language">
        <li v-for="item in preview.counts" :key="item.language">
          {{ languageName(item.language) }} · {{ item.count }}
        </li>
      </ul>
      <p v-if="error" role="alert" class="error">{{ error }}</p>
      <div class="actions">
        <button ref="cancelButton" :disabled="deleting" @click="dialog?.close()">Cancel</button>
        <button class="danger" :disabled="deleting" @click="emit('confirm', preview.confirmation)">
          Delete permanently
        </button>
      </div>
    </template>
  </dialog>
</template>
