<script setup lang="ts">
import { ElButton, ElInput } from 'element-plus'
import 'element-plus/es/components/button/style/css'
import 'element-plus/es/components/input/style/css'
import { computed, onMounted, ref } from 'vue'
import { getLibrary } from '../api/library'
import type { Paper } from '../api/library'
import { checkComparison, comparisonHistory, createComparison, dimensions, exportBibtex,
  exportComparison, getComparison } from '../api/research'
import type { Comparison, HistoryItem } from '../api/research'
import { errorMessage } from '../library/useLibrary'

const papers = ref<Paper[]>([])
const history = ref<HistoryItem[]>([])
const selected = ref<Record<number, string>>({})
const missing = ref<number[]>([])
const current = ref<Comparison>()
const search = ref('')
const page = ref(1)
const pageCount = ref(1)
const loading = ref(false)
const comparing = ref(false)
const opening = ref(false)
const moreHistory = ref(false)
const error = ref('')
const ids = computed(() => Object.keys(selected.value).map(Number))
const matched = computed(() => new Map(current.value?.result.facts.map(fact => [fact.id, fact])))
const titles = computed(() => new Map(current.value?.result.papers.map(paper => [paper.id, paper.title])))

async function run(action: () => Promise<void>) {
  error.value = ''
  try { await action() } catch (reason) { error.value = errorMessage(reason) }
}

async function listPapers(target = 1) {
  if (loading.value) return
  loading.value = true
  await run(async () => {
    const result = await getLibrary({ q: search.value.trim(), page: target })
    papers.value = result.items
    page.value = result.page
    pageCount.value = Math.max(1, Math.ceil(result.total / result.page_size))
  })
  loading.value = false
}

function choose(paper: Paper, checked: boolean) {
  missing.value = []
  if (checked) selected.value[paper.id] = paper.title
  else delete selected.value[paper.id]
}

async function compare() {
  if (comparing.value || ids.value.length < 2) return
  comparing.value = true
  const target = ids.value
  await run(async () => {
    missing.value = await checkComparison(target)
    if (missing.value.length) return
    const result = await createComparison(target)
    current.value = result
    history.value.unshift({ id: result.id, created_at: result.created_at,
      titles: result.result.papers.map(paper => paper.title) })
  })
  comparing.value = false
}

async function open(id: number) {
  if (opening.value || comparing.value) return
  opening.value = true
  await run(async () => { current.value = await getComparison(id) })
  opening.value = false
}

async function listHistory(more = false) {
  await run(async () => {
    const records = await comparisonHistory(more ? history.value.at(-1)?.id : undefined)
    history.value = more ? [...history.value, ...records] : records
    moreHistory.value = records.length === 30
  })
}

onMounted(async () => { await listPapers(); await listHistory() })
</script>

<template>
  <div class="stack">
    <header class="page-intro"><h1>文献对比</h1><p>选择 2 至 5 篇论文，按八个维度核对原文事实和模型归纳。</p></header>
    <p v-if="error" class="panel form-error" role="alert">{{ error }}</p>
    <section class="panel stack">
      <h2>选择论文</h2>
      <form class="actions" @submit.prevent="listPapers()">
        <ElInput v-model="search" aria-label="搜索论文" placeholder="搜索文献库" maxlength="200" />
        <ElButton native-type="submit" :loading="loading">搜索</ElButton>
      </form>
      <div class="paper-options">
        <label v-for="paper in papers" :key="paper.id">
          <input type="checkbox" :checked="Boolean(selected[paper.id])"
            :disabled="comparing || (ids.length >= 5 && !selected[paper.id])"
            @change="choose(paper, ($event.target as HTMLInputElement).checked)">
          {{ paper.title }}
        </label>
        <p v-if="!papers.length && !loading" class="quiet-text">没有匹配的论文。</p>
      </div>
      <div v-if="pageCount > 1" class="actions">
        <ElButton size="small" :disabled="loading || page === 1" @click="listPapers(page - 1)">上一页</ElButton>
        <span>第 {{ page }} / {{ pageCount }} 页</span>
        <ElButton size="small" :disabled="loading || page === pageCount" @click="listPapers(page + 1)">下一页</ElButton>
      </div>
      <div class="actions">
        <ElButton v-for="id in ids" :key="id" size="small" :disabled="comparing"
          @click="delete selected[id]; missing = []">移除 {{ selected[id] }}</ElButton>
      </div>
      <div class="actions">
        <ElButton type="primary" :disabled="ids.length < 2 || opening" :loading="comparing"
          @click="compare">生成对比</ElButton>
        <ElButton :disabled="!ids.length" @click="run(() => exportBibtex(ids))">导出所选 BibTeX</ElButton>
      </div>
      <div v-if="missing.length" role="status">
        <p>以下论文需要先完成分析：</p>
        <ul><li v-for="id in missing" :key="id">
          <RouterLink :to="{ name: 'analysis', params: { paperId: id } }">{{ selected[id] }}</RouterLink>
        </li></ul>
      </div>
    </section>

    <section v-if="history.length" class="panel stack">
      <h2>对比历史</h2>
      <div class="actions">
        <ElButton v-for="item in history" :key="item.id" :disabled="opening || comparing"
          :aria-pressed="current?.id === item.id" @click="open(item.id)">
          #{{ item.id }} · {{ item.titles.join(' / ') }}
        </ElButton>
        <ElButton v-if="moreHistory" @click="listHistory(true)">更早记录</ElButton>
      </div>
    </section>

    <template v-if="current">
      <section class="panel stack">
        <div class="actions">
          <h2>原文事实</h2>
          <ElButton @click="run(() => exportComparison(current!.id))">导出对比 Markdown</ElButton>
        </div>
        <div class="table-scroll" tabindex="0" aria-label="多论文对比矩阵">
          <table>
            <thead><tr><th scope="col">对比维度</th>
              <th v-for="paper in current.result.papers" :key="paper.id" scope="col">{{ paper.title }}</th>
            </tr></thead>
            <tbody><tr v-for="(label, dimension) in dimensions" :key="dimension">
              <th scope="row">{{ label }}</th>
              <td v-for="paper in current.result.papers" :key="paper.id">
                <div v-for="fact in current.result.facts.filter(f => f.paper_id === paper.id && f.dimension === dimension)"
                  :key="fact.id" class="fact"><small>第 {{ fact.page }} 页</small><p>{{ fact.quote }}</p></div>
                <span v-if="!current.result.facts.some(f => f.paper_id === paper.id && f.dimension === dimension)"
                  class="quiet-text">未找到证据</span>
              </td>
            </tr></tbody>
          </table>
        </div>
      </section>
      <section class="panel stack">
        <h2>综合总结与归纳</h2>
        <p v-if="current.provider === 'mock'" class="quiet-text">Mock 演示 · 按证据表述归类</p>
        <p v-if="!current.result.observations.length" class="quiet-text">缺少可支持跨论文归纳的证据。</p>
        <article v-for="(item, index) in current.result.observations" :key="index">
          <strong>{{ dimensions[item.dimension] }} · {{ item.relation === 'shared_focus' ? '共同关注'
            : current.provider === 'mock' ? '引文表述不同' : '侧重点差异' }}</strong>
          <ul><li v-for="id in item.fact_ids" :key="id">
            {{ titles.get(matched.get(id)?.paper_id ?? 0) }} · 第 {{ matched.get(id)?.page }} 页
            <p>{{ matched.get(id)?.quote }}</p>
          </li></ul>
        </article>
      </section>
    </template>
  </div>
</template>

<style scoped>
.paper-options { display: grid; gap: 8px; }
.paper-options label { grid-template-columns: auto minmax(0, 1fr); align-items: baseline; }
.table-scroll { overflow-x: auto; }
table { border-collapse: collapse; width: 100%; min-width: 640px; }
th, td { padding: 10px; text-align: left; vertical-align: top; border: 1px solid var(--line); }
th { background: #f5f7fb; }
th:first-child { min-width: 90px; }
td { min-width: 180px; max-width: 420px; overflow-wrap: anywhere; }
.fact + .fact { margin-top: 9px; }
.fact small, article li { color: var(--muted); }
</style>
