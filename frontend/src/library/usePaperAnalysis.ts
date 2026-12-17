import { computed, ref, watch } from 'vue'
import type { Ref } from 'vue'
import { ApiError } from '../api/client'
import { fetchAnalyses, fetchAnalysis, startAnalysis } from '../api/analyses'
import type { AnalysisDetail, AnalysisRecord } from '../api/analyses'
import { getPaper } from '../api/library'
import type { Paper } from '../api/library'
import { errorMessage } from './useLibrary'

export function usePaperAnalysis(paperId: Readonly<Ref<number | null>>) {
  const paper = ref<Paper>()
  const history = ref<AnalysisRecord[]>([])
  const current = ref<AnalysisDetail>()
  const loading = ref(false)
  const starting = ref(false)
  const loadingMore = ref(false)
  const hasMore = ref(false)
  const error = ref('')
  const running = computed(() => history.value.find((record) => record.status === 'running'))
  let refresh: (() => void) | undefined
  let selection = 0

  async function select(id: number) {
    const paperKey = paperId.value
    if (!paperKey) return
    const version = ++selection
    error.value = ''
    try {
      const detail = await fetchAnalysis(paperKey, id)
      if (paperId.value === paperKey && version === selection) current.value = detail
    } catch (reason) {
      if (paperId.value === paperKey && version === selection) error.value = errorMessage(reason)
    }
  }

  watch(paperId, (id, _previous, onCleanup) => {
    let active = true
    let timer: ReturnType<typeof setTimeout> | undefined
    onCleanup(() => {
      active = false
      clearTimeout(timer)
      refresh = undefined
    })
    selection++
    paper.value = undefined
    history.value = []
    current.value = undefined
    error.value = ''
    hasMore.value = false
    starting.value = false
    loadingMore.value = false
    loading.value = Boolean(id)
    if (!id) return

    async function poll() {
      if (!active || !id || !running.value) return
      try {
        const result = await fetchAnalysis(id, running.value.id)
        if (!active) return
        history.value = history.value.map((item) => item.id === result.id ? result : item)
        if (current.value?.id === result.id || !current.value) current.value = result
        if (result.status !== 'running') return
      } catch (reason) {
        if (!active) return
        error.value = errorMessage(reason)
      }
      timer = setTimeout(poll, 2500)
    }

    async function load() {
      if (!id) return
      clearTimeout(timer)
      loading.value = true
      error.value = ''
      try {
        const [record, records] = await Promise.all([getPaper(id), fetchAnalyses(id)])
        if (!active) return
        paper.value = record
        history.value = records
        hasMore.value = records.length === 20
        if (records[0]) await select(records[0].id)
        if (active && running.value) timer = setTimeout(poll, 1200)
      } catch (reason) {
        if (active) error.value = errorMessage(reason)
      } finally {
        if (active) loading.value = false
      }
    }
    refresh = () => { void load() }
    refresh()
  }, { immediate: true })

  async function run() {
    const id = paperId.value
    if (!id || starting.value || running.value) return
    starting.value = true
    error.value = ''
    try {
      await startAnalysis(id)
      if (paperId.value === id) refresh?.()
    } catch (reason) {
      if (paperId.value !== id) return
      if (reason instanceof ApiError && reason.status === 409) refresh?.()
      else error.value = errorMessage(reason)
    } finally {
      if (paperId.value === id) starting.value = false
    }
  }

  async function more() {
    const id = paperId.value
    const oldest = history.value.at(-1)?.id
    if (!id || !oldest || loadingMore.value) return
    loadingMore.value = true
    try {
      const records = await fetchAnalyses(id, oldest)
      if (paperId.value === id) {
        history.value.push(...records)
        hasMore.value = records.length === 20
      }
    } catch (reason) {
      if (paperId.value === id) error.value = errorMessage(reason)
    } finally {
      if (paperId.value === id) loadingMore.value = false
    }
  }

  return { paper, history, current, loading, starting, loadingMore, hasMore, error, running,
    select, run, more, reload: () => refresh?.() }
}
