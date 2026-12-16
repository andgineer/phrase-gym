<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { takeTransfers } from './takeTransfers'
import { resetDiscardedLearnerDataOnce } from './discardedLearnerData'
import type { DeletionTarget } from './libraryTypes'
import LibraryPanel from './components/LibraryPanel.vue'
import SettingsPanel from './components/SettingsPanel.vue'
import AppShell from './components/AppShell.vue'
import CoachPage from './components/CoachPage.vue'
import { pageOf, useAppNavigation, type Page } from './composables/useAppNavigation'
import CleanupNotice from './components/CleanupNotice.vue'
import DeleteDialog from './components/DeleteDialog.vue'
import LanguageLine from './components/LanguageLine.vue'
import PracticeEntry from './components/PracticeEntry.vue'
import TakeRejections from './components/TakeRejections.vue'
import StudyCard from './components/StudyCard.vue'
import { usePracticeSession } from './composables/usePracticeSession'
import { useSettings } from './composables/useSettings'
import { usePageReturn } from './composables/usePageReturn'
import { loadLanguageLine, showLanguage } from './composables/useLanguageLine'
import { useDatedMessage } from './learningDay'
import { shownLanguages, type LearningLanguage } from './languages'

const { screen, language, show, select, resolve } = useAppNavigation(navigate, shownLanguages)
const { autoplayReference, loadSettings, loadPreferences, saveSettings, savingSettings } =
  useSettings()
const session = usePracticeSession(language, autoplayReference)
const { practice, playback, capture } = session
const initialized = ref(false)
const startupError = ref('')
const lessonId = ref('')
const entryKey = ref(0)
const coachDraft = ref('')
const coachReplaces = ref('')
const pendingDelete = ref<DeletionTarget | null>(null)
// Owned here so the library, remounted after a finished Practice card, reopens its details.
const detailsPhrase = ref<string | null>(null)
const card = computed(() => practice.view.value.card)
const entryMessage = useDatedMessage(() => practice.view.value)

// An exhausted traversal returns to entry; a finished Practice card returns to its details.
watch(card, (current, previous) => {
  if (current || screen.value !== 'card') return
  if (previous?.mode === 'practice') detailsPhrase.value = previous.phrase_id
  show(previous?.mode === 'practice' ? 'library' : 'entry')
})

// Only this open's own card counts; a card left in the client is never shown again.
async function start(open: () => Promise<boolean>) {
  if (!(await open())) return
  detailsPhrase.value = null
  show('card')
}

const daily = () => start(() => practice.openDaily(lessonId.value || null))
const extra = () => start(() => practice.openExtra(lessonId.value || null))
const retryExtra = () => start(practice.retryExtra)

async function practisePhrase(phraseId: string) {
  await session.settleMedia()
  await start(() => practice.openPhrase(phraseId))
}

async function navigate(next: Page, nextLanguage: LearningLanguage) {
  await session.leave()
  void takeTransfers.flush()
  detailsPhrase.value = null
  coachDraft.value = ''
  coachReplaces.value = ''
  // A lesson choice, a failed Extra and every mounted page belong to their language.
  if (nextLanguage !== language.value) {
    lessonId.value = ''
    practice.forgetExtra()
    entryKey.value++
  }
  language.value = nextLanguage
  if (next === 'entry') entryKey.value++
  show(next)
  // The entry never holds a card, so a failed open cannot fall back to a stale one.
  practice.closeCard()
}

async function openCoach(text: string, nextLanguage = language.value, replaces = '') {
  await showLanguage(nextLanguage).catch(() => null)
  await select('coach', nextLanguage)
  coachReplaces.value = replaces
  coachDraft.value = text
}

async function deletedCard() {
  const target = pendingDelete.value
  pendingDelete.value = null
  if (!target) return
  await session.settleMedia()
  session.forgetDeletedPhrase(target.id)
  if (card.value?.phrase_id !== target.id) return
  if (card.value.mode !== 'practice') return practice.openDaily()
  // The deleted phrase has no details to return to.
  show('library')
  detailsPhrase.value = null
  practice.closeCard()
}

async function initialize() {
  initialized.value = false
  startupError.value = ''
  try {
    await resetDiscardedLearnerDataOnce()
    await Promise.all([loadPreferences(), loadLanguageLine(), takeTransfers.recover()])
    resolve()
    initialized.value = true
  } catch (cause) {
    startupError.value = String(cause)
  }
}

onMounted(initialize)
usePageReturn(() => Promise.all([loadPreferences(), loadLanguageLine().catch(() => null)]))
</script>

<template>
  <AppShell :screen="screen" :language="language" :initialized="initialized" @navigate="select">
    <LanguageLine
      v-if="initialized && screen !== 'settings'"
      :language="language"
      @select="(code) => select(pageOf(screen), code)"
    />
    <CleanupNotice v-if="initialized" />
    <TakeRejections />
    <p v-if="startupError" class="error" role="alert">
      {{ startupError }} <button @click="initialize">Retry connection</button>
    </p>
    <p v-else-if="!initialized" role="status">Loading…</p>
    <CoachPage
      v-else-if="screen === 'coach'"
      :key="entryKey"
      :language="language"
      :draft="coachDraft"
      :replaces="coachReplaces"
      @choose-lesson="openCoach"
    />
    <SettingsPanel
      v-else-if="screen === 'settings'"
      :load-settings="loadSettings"
      :save-settings="saveSettings"
      :saving="savingSettings"
    />
    <LibraryPanel
      v-else-if="screen === 'library'"
      :key="entryKey"
      v-model:lesson-id="lessonId"
      :language="language"
      :disabled="practice.busy.value"
      v-model:opened="detailsPhrase"
      :play="playback.play"
      :stop-playback="playback.stop"
      @practice="practisePhrase"
      @coach="openCoach"
      @deleted="($event) => $event.forEach(session.forgetDeletedPhrase)"
    />
    <template v-else-if="screen === 'card' && card">
      <StudyCard
        :card="card"
        :language="language"
        :reviewed-cards="practice.reviewedCards.value"
        :review-index="session.reviewIndex.value"
        :play-recording="playback.compare"
        :stop-playback="playback.stop"
        :progress="practice.view.value.progress"
        :details-open="practice.view.value.detailsOpen"
        :capturing="capture.capturing.value"
        :requesting="capture.requesting.value"
        :processing="capture.processing.value"
        :playing-url="playback.playingUrl.value"
        :busy="practice.cardBusy.value || session.completing.value || practice.gradingSkipped.value"
        :has-take="session.latestTake.value !== null"
        :failed-takes="takeTransfers.failedCount.value"
        :retrying-save="takeTransfers.retrying.value"
        :capture-error="capture.error.value"
        :practice-error="practice.error.value"
        :can-retry="practice.pending.value !== null"
        @control="session.controlAudio"
        @browse="session.browse"
        @show="session.reveal"
        @details="practice.toggleDetails()"
        @new-cue="practice.newCue"
        @hint="practice.hint"
        @complete="session.complete"
        @grade-skipped="practice.gradeSkipped"
        @remove="pendingDelete = $event"
        @play-phrase="session.playReference"
        @play-mine="session.playMine"
        @compare="session.compareMine"
        @retry-save="takeTransfers.retry"
        @retry-completion="practice.retry"
      />
    </template>
    <template v-else>
      <PracticeEntry
        :key="entryKey"
        v-model:lesson-id="lessonId"
        :language="language"
        :message="entryMessage"
        :error="practice.error.value"
        :busy="practice.busy.value"
        :can-retry-extra="practice.pendingExtra.value !== null"
        @daily="daily"
        @extra="extra"
        @retry-extra="retryExtra"
      />
    </template>
    <p v-if="screen === 'library' && practice.error.value" class="error" role="alert">
      {{ practice.error.value }}
    </p>
    <p v-if="playback.error.value" class="error" role="alert">{{ playback.error.value }}</p>
    <DeleteDialog :target="pendingDelete" @cancel="pendingDelete = null" @deleted="deletedCard" />
  </AppShell>
</template>
