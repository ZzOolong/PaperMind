<script setup lang="ts">
import { ElButton, ElInput } from 'element-plus'
import 'element-plus/es/components/button/style/css'
import 'element-plus/es/components/input/style/css'
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { deletePaper, getClassification, getPaper, parseMessage, savePaper } from '../api/library'
import type { LibraryItem, Paper } from '../api/library'
import { errorMessage } from '../library/useLibrary'

const route = useRoute()
const router = useRouter()
const isNew = computed(() => route.params.paperId === 'new')
const paper = ref<Paper | null>(null)
const folders = ref<LibraryItem[]>([])
const tags = ref<LibraryItem[]>([])
const loading = ref(false)
const working = ref(false)
const ready = ref(false)
const confirmDelete = ref(false)
const error = ref('')
const notice = ref('')
const initialForm = () => ({ title: '', authors: '', abstract: '', doi: '', year: '', folder: '', tags: [] as number[] })
const form = ref(initialForm())

watch(() => route.params.paperId, async (key, _old, onCleanup) => {
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  paper.value = null
  form.value = initialForm()
  ready.value = false
  confirmDelete.value = false
  error.value = ''
  notice.value = ''
  loading.value = true
  try {
    const [folderList, tagList, record] = await Promise.all([
      getClassification('folders'), getClassification('tags'),
      key === 'new' ? Promise.resolve(null) : getPaper(Number(key), controller.signal),
    ])
    if (controller.signal.aborted) return
    folders.value = folderList
    tags.value = tagList
    paper.value = record
    if (record) {
      form.value = {
        title: record.title, authors: record.authors ?? '', abstract: record.abstract ?? '',
        doi: record.doi ?? '', year: record.publication_year?.toString() ?? '',
        folder: record.folder_id?.toString() ?? '', tags: record.tags.map((tag) => tag.id),
      }
    }
    ready.value = true
  } catch (reason) {
    if (!controller.signal.aborted) error.value = errorMessage(reason)
  } finally {
    if (!controller.signal.aborted) loading.value = false
  }
}, { immediate: true })

async function save() {
  if (working.value || !form.value.title.trim()) return
  const key = route.params.paperId
  working.value = true
  error.value = ''
  notice.value = ''
  try {
    const value = form.value
    const result = await savePaper({
      title: value.title.trim(), authors: value.authors.trim() || null,
      abstract: value.abstract.trim() || null, doi: value.doi.trim() || null,
      publication_year: value.year ? Number(value.year) : null,
      folder_id: value.folder ? Number(value.folder) : null, tag_ids: value.tags,
    }, paper.value?.id)
    if (route.params.paperId !== key) return
    if (isNew.value) await router.replace({ name: 'paper', params: { paperId: result.id } })
    else paper.value = result
    notice.value = '题录已保存。'
  } catch (reason) {
    if (route.params.paperId === key) error.value = errorMessage(reason)
  } finally {
    working.value = false
  }
}

async function remove() {
  if (!paper.value || working.value) return
  const key = route.params.paperId
  working.value = true
  error.value = ''
  try {
    await deletePaper(paper.value.id)
    if (route.params.paperId === key) await router.replace({ name: 'library' })
  } catch (reason) {
    if (route.params.paperId === key) error.value = errorMessage(reason)
  } finally {
    working.value = false
  }
}
</script>

<template>
  <div class="stack">
    <RouterLink :to="{ name: 'library' }">返回文献库</RouterLink>
    <header class="page-intro">
      <h1>{{ isNew ? '新建题录' : '文献详情' }}</h1>
      <p v-if="!isNew && paper">{{ parseMessage(paper.document) }}</p>
    </header>
    <p v-if="loading" role="status">正在加载文献…</p>
    <p v-if="error" class="form-error" role="alert">{{ error }}</p>
    <p v-if="notice" class="form-success" role="status">{{ notice }}</p>
    <form v-if="ready" class="panel stack" @submit.prevent="save">
      <label>标题<ElInput v-model="form.title" maxlength="512" required /></label>
      <label>作者<ElInput v-model="form.authors" maxlength="2048" /></label>
      <div class="metadata-row">
        <label>DOI<ElInput v-model="form.doi" maxlength="255" /></label>
        <label>出版年份<input v-model="form.year" type="number" min="1000" max="9999" step="1"></label>
        <label>文件夹<select v-model="form.folder">
          <option value="">未归档</option>
          <option v-for="item in folders" :key="item.id" :value="String(item.id)">{{ item.name }}</option>
        </select></label>
      </div>
      <label>摘要<ElInput v-model="form.abstract" type="textarea" :rows="5" maxlength="12000" /></label>
      <fieldset v-if="tags.length">
        <legend>标签</legend>
        <div class="tag-options"><label v-for="tag in tags" :key="tag.id">
          <input v-model="form.tags" type="checkbox" :value="tag.id">{{ tag.name }}
        </label></div>
      </fieldset>
      <div class="actions">
        <ElButton type="primary" native-type="submit" :disabled="!form.title.trim()" :loading="working">保存题录</ElButton>
        <RouterLink v-if="paper?.document" class="action-link" :to="{ name: 'reader', params: { paperId: paper.id } }">阅读 PDF</RouterLink>
        <RouterLink v-if="paper?.document" class="action-link" :to="{ name: 'analysis', params: { paperId: paper.id } }">AI 分析</RouterLink>
        <ElButton v-if="paper && !confirmDelete" type="danger" plain :disabled="working" @click="confirmDelete = true">删除文献</ElButton>
      </div>
      <div v-if="confirmDelete" class="delete-confirm" role="alert">
        <p>删除将移除题录、PDF 和阅读进度。</p>
        <ElButton type="danger" :disabled="working" @click="remove">确认删除</ElButton>
        <ElButton :disabled="working" @click="confirmDelete = false">取消</ElButton>
      </div>
    </form>
  </div>
</template>

<style scoped>
.metadata-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 140px), 1fr)); gap: 12px; }
fieldset { margin: 0; padding: 10px; border: 1px solid var(--line); border-radius: 8px; }
.tag-options { display: flex; flex-wrap: wrap; gap: 14px; }
.tag-options label { display: flex; align-items: center; gap: 4px; }
.delete-confirm { padding: 12px; background: #fff4f4; border-radius: 8px; }
.delete-confirm p { margin-bottom: 9px; }
</style>
