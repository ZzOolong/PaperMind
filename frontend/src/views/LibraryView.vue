<script setup lang="ts">
import { Upload } from '@element-plus/icons-vue'
import { ElButton, ElInput, ElProgress } from 'element-plus'
import 'element-plus/es/components/button/style/css'
import 'element-plus/es/components/input/style/css'
import 'element-plus/es/components/progress/style/css'
import { computed, onMounted, ref } from 'vue'
import { parseMessage } from '../api/library'
import ClassificationPanel from '../components/ClassificationPanel.vue'
import { useLibrary } from '../library/useLibrary'

const {
  papers, folders, tags, q, folder, tag, page, pageSize, total, loading, loadError,
  classificationError, uploading, uploadPercent, uploadNotice, uploadError,
  load, loadClassification, applyFilters, changePage, classificationChanged, upload,
} = useLibrary()
const picker = ref<HTMLInputElement | null>(null)
const lastPage = computed(() => Math.max(1, Math.ceil(total.value / pageSize.value)))

onMounted(() => { void load(); void loadClassification() })

function pickFile(event: Event) {
  const input = event.currentTarget as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (file) void upload(file)
}
</script>

<template>
  <div class="stack">
    <header class="library-heading">
      <div class="page-intro"><h1>文献库</h1><p>管理论文题录与 PDF 原文。</p></div>
      <div class="actions">
        <RouterLink class="action-link" :to="{ name: 'paper', params: { paperId: 'new' } }">新建题录</RouterLink>
        <input ref="picker" type="file" accept=".pdf,application/pdf" hidden @change="pickFile">
        <ElButton :icon="Upload" type="primary" :loading="uploading" @click="picker?.click()">上传 PDF</ElButton>
      </div>
    </header>
    <div v-if="uploading" class="panel upload" role="status">
      <p>{{ uploadPercent === 100 ? '文件已传输，正在验证与解析 PDF…' : '正在上传 PDF…' }}</p>
      <ElProgress :percentage="uploadPercent ?? 0" :indeterminate="uploadPercent === null || uploadPercent === 100" />
    </div>
    <p v-if="uploadNotice" class="form-success" role="status">{{ uploadNotice }}</p>
    <p v-if="uploadError" class="form-error" role="alert">{{ uploadError }}</p>
    <form class="panel filters" @submit.prevent="applyFilters">
      <label>搜索文献<ElInput v-model="q" maxlength="200" placeholder="标题、作者、摘要或 DOI" /></label>
      <label>文件夹<select v-model="folder" @change="applyFilters">
        <option value="">全部文件夹</option>
        <option v-for="item in folders" :key="item.id" :value="String(item.id)">{{ item.name }}</option>
      </select></label>
      <label>标签<select v-model="tag" @change="applyFilters">
        <option value="">全部标签</option>
        <option v-for="item in tags" :key="item.id" :value="String(item.id)">{{ item.name }}</option>
      </select></label>
      <ElButton type="primary" native-type="submit">搜索</ElButton>
    </form>
    <div class="classifications">
      <ClassificationPanel kind="folders" label="文件夹" :items="folders" @changed="classificationChanged" />
      <ClassificationPanel kind="tags" label="标签" :items="tags" @changed="classificationChanged" />
    </div>
    <p v-if="classificationError" class="form-error" role="alert">{{ classificationError }}</p>
    <p v-if="loading" class="quiet-text" role="status">正在加载文献…</p>
    <div v-else-if="loadError" class="panel" role="alert">
      <p class="form-error">{{ loadError }}</p><ElButton @click="load">重试</ElButton>
    </div>
    <section v-else-if="!papers.length" class="panel quiet-text">暂无符合条件的文献。</section>
    <section v-else class="panel results" aria-label="文献列表">
      <article v-for="paper in papers" :key="paper.id" class="result">
        <div class="citation">
          <h2><RouterLink :to="{ name: 'paper', params: { paperId: paper.id } }">{{ paper.title }}</RouterLink></h2>
          <p v-if="paper.authors || paper.publication_year" class="quiet-text">
            {{ [paper.authors, paper.publication_year].filter(Boolean).join(' · ') }}
          </p>
          <p class="result-info">
            <span>{{ parseMessage(paper.document) }}</span>
            <span v-for="item in paper.tags" :key="item.id" class="label-chip">{{ item.name }}</span>
          </p>
        </div>
        <div class="actions">
          <RouterLink class="action-link" :to="{ name: 'notes', query: { paperId: paper.id } }">笔记</RouterLink>
          <template v-if="paper.document">
          <RouterLink class="action-link" :to="{ name: 'reader', params: { paperId: paper.id } }">阅读 PDF</RouterLink>
          <RouterLink class="action-link" :to="{ name: 'analysis', params: { paperId: paper.id } }">AI 分析</RouterLink>
          </template>
        </div>
      </article>
    </section>
    <nav v-if="total" class="pagination" aria-label="文献分页">
      <ElButton :disabled="loading || page <= 1" @click="changePage(page - 1)">上一页</ElButton>
      <span>第 {{ page }} / {{ lastPage }} 页 · {{ total }} 篇</span>
      <ElButton :disabled="loading || page >= lastPage" @click="changePage(page + 1)">下一页</ElButton>
    </nav>
  </div>
</template>

<style scoped>
.library-heading, .result { display: flex; justify-content: space-between; align-items: center; gap: 15px; flex-wrap: wrap; }
.filters { display: grid; grid-template-columns: minmax(150px, 2fr) repeat(2, minmax(100px, 1fr)) auto; gap: 12px; align-items: end; }
.classifications { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 220px), 1fr)); gap: 12px; }
.results { padding-block: 0; }
.result { padding: 16px 0; }
.result + .result { border-top: 1px solid var(--line); }
.citation { min-width: 0; overflow-wrap: anywhere; }
.result-info { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin-top: 5px; color: var(--muted); font-size: .82rem; }
.result-info .label-chip { font-size: .75rem; }
.label-chip { padding: 3px 7px; border-radius: 5px; background: #edf2ff; color: #23499c; }
.pagination { display: flex; flex-wrap: wrap; align-items: center; justify-content: end; gap: 10px; }
.upload p { margin-bottom: 8px; }
@media (max-width: 920px) { .filters { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
</style>
