import { onScopeDispose, ref } from 'vue'
import { ApiError } from '../api/client'
import { getClassification, getLibrary, uploadPdf } from '../api/library'
import type { LibraryItem, Paper } from '../api/library'

export function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : '操作失败，请稍后重试。'
}

export function useLibrary() {
  const papers = ref<Paper[]>([])
  const folders = ref<LibraryItem[]>([])
  const tags = ref<LibraryItem[]>([])
  const q = ref('')
  const appliedQuery = ref('')
  const folder = ref('')
  const tag = ref('')
  const page = ref(1)
  const pageSize = ref(20)
  const total = ref(0)
  const loading = ref(false)
  const loadError = ref('')
  const classificationError = ref('')
  const uploading = ref(false)
  const uploadPercent = ref<number | null>(null)
  const uploadNotice = ref('')
  const uploadError = ref('')
  let active: AbortController | undefined

  async function load() {
    active?.abort()
    const request = new AbortController()
    active = request
    loading.value = true
    loadError.value = ''
    try {
      const result = await getLibrary({
        q: appliedQuery.value, page: page.value,
        folder_id: folder.value ? Number(folder.value) : undefined,
        tag_id: tag.value ? Number(tag.value) : undefined,
      }, request.signal)
      if (request.signal.aborted) return
      papers.value = result.items
      total.value = result.total
      pageSize.value = result.page_size
    } catch (error) {
      if (!request.signal.aborted) loadError.value = errorMessage(error)
    } finally {
      if (!request.signal.aborted) loading.value = false
    }
  }

  async function loadClassification() {
    classificationError.value = ''
    try {
      const [folderResult, tagResult] = await Promise.all([
        getClassification('folders'), getClassification('tags'),
      ])
      folders.value = folderResult
      tags.value = tagResult
      if (!folderResult.some((item) => String(item.id) === folder.value)) folder.value = ''
      if (!tagResult.some((item) => String(item.id) === tag.value)) tag.value = ''
    } catch (error) {
      classificationError.value = errorMessage(error)
    }
  }

  function applyFilters() {
    appliedQuery.value = q.value.trim()
    page.value = 1
    return load()
  }

  async function classificationChanged() {
    await loadClassification()
    await applyFilters()
  }

  async function upload(file: File) {
    if (uploading.value) return
    uploading.value = true
    uploadNotice.value = ''
    uploadError.value = ''
    uploadPercent.value = null
    try {
      const paper = await uploadPdf(file, (percent) => { uploadPercent.value = percent })
      uploadNotice.value = `已导入「${paper.title}」。`
      folder.value = ''
      tag.value = ''
      q.value = ''
      await applyFilters()
    } catch (error) {
      uploadError.value = errorMessage(error)
    } finally {
      uploading.value = false
    }
  }

  function changePage(next: number) {
    page.value = next
    return load()
  }

  onScopeDispose(() => active?.abort())
  return {
    papers, folders, tags, q, folder, tag, page, pageSize, total, loading, loadError,
    classificationError, uploading, uploadPercent, uploadNotice, uploadError,
    load, loadClassification, applyFilters, changePage, classificationChanged, upload,
  }
}
