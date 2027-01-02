import { ref, type Ref } from 'vue'
import { postPractice } from '../practiceApi'
import { keepCounts } from '../practiceReads'
import type { PracticeView } from '../practiceReducer'
import type { GradeSkippedResult, Rating, ReviewedCard } from '../studyTypes'

type Run = {
  view: Ref<PracticeView>
  busy: Ref<boolean>
  error: Ref<string>
  epoch: () => number
}

// The cards finished in this run; one skipped at its recall can still be graded.
export function useReviewedCards({ view, busy, error, epoch }: Run) {
  const reviewedCards = ref<ReviewedCard[]>([])
  const gradingSkipped = ref(false)

  async function gradeSkipped(completionId: string, rating: Rating) {
    const skipped = reviewedCards.value.find((card) => card.completionId === completionId)
    if (busy.value || gradingSkipped.value || skipped?.outcome !== 'skipped') return
    const mine = epoch()
    gradingSkipped.value = true
    error.value = ''
    try {
      const result = await postPractice<GradeSkippedResult>(
        'grade-skipped',
        {
          completion_id: completionId,
          rating,
        },
        ({ counts }) => keepCounts(counts),
      )
      if (mine === epoch() && result.receipt.rating) {
        skipped.outcome = result.receipt.rating
        view.value = { ...view.value, progress: result.progress }
      }
    } catch (cause) {
      if (mine === epoch()) error.value = String(cause)
    } finally {
      if (mine === epoch()) gradingSkipped.value = false
    }
  }

  return { reviewedCards, gradingSkipped, gradeSkipped }
}
