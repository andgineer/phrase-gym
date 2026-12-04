<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { cachedRead } from '../readCache'
import { syncReads } from '../composables/usePageReturn'
import type { components } from '../api.generated'
import { hashFor, type Page, type Screen } from '../composables/useAppNavigation'
import type { LearningLanguage } from '../languages'

defineProps<{ screen: Screen; language: LearningLanguage; initialized: boolean }>()
const emit = defineEmits<{ navigate: [page: Page] }>()
const pages: { page: Page; label: string }[] = [
  { page: 'entry', label: 'Practice' },
  { page: 'library', label: 'Library' },
  { page: 'coach', label: 'Coach' },
  { page: 'settings', label: 'Settings' },
]
const version = ref('')
const syncing = ref(false)
const syncs = ref(0)
async function readVersion() {
  try {
    version.value = (await cachedRead<components['schemas']['Health']>('/health', [])).version
  } catch {
    // Practice remains usable if the version read fails.
  }
}
async function sync() {
  syncing.value = true
  try {
    await syncReads()
    await readVersion()
  } finally {
    syncing.value = false
    syncs.value++
  }
}
onMounted(readVersion)
</script>

<template>
  <div class="shell">
    <div class="brand-row">
      <a
        class="brand"
        :href="hashFor(language, 'entry')"
        @click.prevent="emit('navigate', 'entry')"
      >
        Phrase Gym<span>◌</span>
      </a>
      <span class="brand-meta">
        <span v-if="version" class="muted app-version">v{{ version }}</span>
        <button
          type="button"
          class="sync-button"
          :disabled="syncing"
          :data-syncs="syncs"
          title="Read the latest data from Phrase Gym"
          @click="sync"
        >
          {{ syncing ? 'Syncing…' : 'Sync' }}
        </button>
      </span>
    </div>
    <nav v-if="initialized" class="page-tabs" aria-label="Pages">
      <button
        v-for="item in pages"
        :key="item.page"
        :aria-current="(screen === 'card' ? 'entry' : screen) === item.page ? 'page' : undefined"
        @click="emit('navigate', item.page)"
      >
        {{ item.label }}
      </button>
    </nav>
    <main>
      <h1 class="visually-hidden">
        {{ pages.find((item) => item.page === screen)?.label ?? 'Practice' }}
      </h1>
      <slot />
    </main>
  </div>
</template>
