<script setup lang="ts">
import { computed } from 'vue'
import RatingButtons from './RatingButtons.vue'
import type { Card, Outcome, Rating, ReviewedCard } from '../studyTypes'

const props = defineProps<{
  card: Card
  reviewed: ReviewedCard | null
  hasPrevious: boolean
  busy: boolean
  capturing: boolean
  requesting: boolean
  processing: boolean
}>()
defineEmits<{ previous: []; next: []; grade: [rating: Rating]; continue: [] }>()

const isRating = (outcome?: Outcome): outcome is Rating =>
  outcome !== undefined && outcome !== 'skipped' && outcome !== 'continued'
const savedGrade = computed(() => {
  const outcome = props.reviewed?.outcome
  return isRating(outcome) ? outcome : undefined
})
const graded = computed(() => props.card.stage === 'recall')
</script>

<template>
  <div class="rating-dock">
    <div class="ratings">
      <button
        class="rating-navigation"
        aria-label="Previous card"
        title="Previous card"
        :disabled="!hasPrevious || busy || capturing || requesting || processing"
        @click="$emit('previous')"
      >
        <span class="rating-chevron previous-chevron" aria-hidden="true" />
      </button>
      <template v-if="card.revealed">
        <RatingButtons
          v-if="graded"
          :disabled="!!savedGrade || busy || requesting || processing"
          :return-days="savedGrade ? null : card.return_days"
          :selected="savedGrade"
          @complete="$emit('grade', $event)"
        />
        <button
          v-else-if="!reviewed"
          class="primary continue"
          :disabled="busy || requesting || processing"
          @click="$emit('continue')"
        >
          Continue
        </button>
        <button
          class="rating-navigation next-navigation"
          :aria-label="reviewed ? 'Next card' : 'Skip'"
          :title="reviewed ? 'Next card' : 'Skip'"
          :disabled="busy || requesting || processing || (!!reviewed && capturing)"
          @click="$emit('next')"
        >
          <span class="rating-chevron" aria-hidden="true" />
        </button>
      </template>
    </div>
  </div>
</template>
