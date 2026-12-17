import { getDocument, GlobalWorkerOptions } from 'pdfjs-dist'
import type { PDFDocumentLoadingTask, PDFDocumentProxy, RenderTask } from 'pdfjs-dist'
import workerUrl from 'pdfjs-dist/build/pdf.worker.min.mjs?url'
import { onScopeDispose, ref, shallowRef, watch } from 'vue'
import type { Ref } from 'vue'
import { getPaper, getPdf, saveProgress } from '../api/library'
import type { Paper } from '../api/library'
import { accessToken } from '../auth/token'
import { errorMessage } from './useLibrary'

GlobalWorkerOptions.workerSrc = workerUrl
const assets = `${import.meta.env.BASE_URL}pdfjs/`
const queuedProgress = new Map<number, Promise<void>>()

export function usePdfReader(paperId: Readonly<Ref<number | null>>, requestedPage: Readonly<Ref<number>>) {
  const paper = ref<Paper | null>(null)
  const pdf = shallowRef<PDFDocumentProxy>()
  const canvas = ref<HTMLCanvasElement | null>(null)
  const page = ref(1)
  const pageInput = ref('1')
  const zoom = ref(100)
  const loading = ref(false)
  const rendering = ref(false)
  const error = ref('')
  const renderError = ref('')
  const progress = ref('')
  let renderTask: RenderTask | undefined
  let renderVersion = 0
  let progressVersion = 0

  watch([paperId, requestedPage], async ([id, target], _old, onCleanup) => {
    const controller = new AbortController()
    let loadingTask: PDFDocumentLoadingTask | undefined
    onCleanup(() => {
      controller.abort()
      renderVersion++
      renderTask?.cancel()
      void loadingTask?.destroy().catch(() => {})
    })

    pdf.value = undefined
    paper.value = null
    page.value = 1
    pageInput.value = '1'
    zoom.value = 100
    loading.value = false
    error.value = ''
    renderError.value = ''
    progress.value = ''
    if (!id) return
    loading.value = true
    try {
      // An immediately reopened paper must include the last queued page update.
      await queuedProgress.get(id)
      const record = await getPaper(id, controller.signal)
      if (controller.signal.aborted) return
      paper.value = record
      if (!record.document) return
      const data = await getPdf(id, controller.signal)
      if (controller.signal.aborted) return
      loadingTask = getDocument({
        data, cMapUrl: `${assets}cmaps/`, cMapPacked: true,
        standardFontDataUrl: `${assets}standard_fonts/`, wasmUrl: `${assets}wasm/`,
        iccUrl: `${assets}iccs/`, enableXfa: false,
      })
      const loaded = await loadingTask.promise
      if (controller.signal.aborted) return
      page.value = Number.isSafeInteger(target) && target >= 1 && target <= loaded.numPages
        ? target : Math.min(record.document.last_page, loaded.numPages)
      pageInput.value = String(page.value)
      pdf.value = loaded
    } catch (reason) {
      if (!controller.signal.aborted) error.value = errorMessage(reason)
    } finally {
      if (!controller.signal.aborted) loading.value = false
    }
  }, { immediate: true })

  watch([pdf, canvas, page, zoom], async ([document, surface, current, scale]) => {
    const version = ++renderVersion
    const previousTask = renderTask
    if (previousTask) {
      previousTask.cancel()
      await previousTask.promise.catch(() => {})
      if (renderTask === previousTask) renderTask = undefined
    }
    if (version !== renderVersion) return
    rendering.value = false
    renderError.value = ''
    if (!document || !surface) return
    rendering.value = true
    try {
      const currentPage = await document.getPage(current)
      if (version !== renderVersion) return
      const viewport = currentPage.getViewport({ scale: scale / 100 })
      if (!Number.isFinite(viewport.width) || !Number.isFinite(viewport.height)
        || viewport.width <= 0 || viewport.height <= 0) throw new Error('Invalid page size')
      const dpr = Math.min(window.devicePixelRatio || 1,
        Math.sqrt(12_000_000 / (viewport.width * viewport.height)),
        8192 / Math.max(viewport.width, viewport.height))
      surface.width = Math.max(1, Math.floor(viewport.width * dpr))
      surface.height = Math.max(1, Math.floor(viewport.height * dpr))
      surface.style.width = `${viewport.width}px`
      surface.style.height = `${viewport.height}px`
      const task = currentPage.render({
        canvas: surface, viewport, transform: [dpr, 0, 0, dpr, 0, 0],
      })
      renderTask = task
      try {
        await task.promise
      } finally {
        if (renderTask === task) renderTask = undefined
      }
    } catch {
      if (version === renderVersion) renderError.value = '无法绘制此页，请尝试切换页码或缩放。'
    } finally {
      if (version === renderVersion) rendering.value = false
    }
  }, { flush: 'post' })

  function queueProgress(id: number, target: number) {
    const version = ++progressVersion
    const token = accessToken()
    progress.value = '正在保存进度…'
    const pending = (queuedProgress.get(id) ?? Promise.resolve()).then(async () => {
      if (accessToken() !== token) return
      try {
        await saveProgress(id, target)
        if (paperId.value === id && version === progressVersion) progress.value = '进度已保存'
      } catch (reason) {
        if (paperId.value === id && version === progressVersion) {
          progress.value = `进度未保存：${errorMessage(reason)}`
        }
      }
    })
    queuedProgress.set(id, pending)
    void pending.finally(() => {
      if (queuedProgress.get(id) === pending) queuedProgress.delete(id)
    })
  }

  function goTo(target: number) {
    if (!pdf.value || !Number.isSafeInteger(target) || target < 1 || target > pdf.value.numPages) {
      pageInput.value = String(page.value)
      return
    }
    pageInput.value = String(target)
    if (page.value === target) return
    page.value = target
    if (paperId.value) queueProgress(paperId.value, target)
  }

  function changeZoom(value: number) {
    zoom.value = Math.min(250, Math.max(50, value))
  }

  onScopeDispose(() => { renderVersion++; renderTask?.cancel() })
  return { paper, pdf, canvas, page, pageInput, zoom, loading, rendering, error, renderError, progress,
    goTo, changeZoom }
}
