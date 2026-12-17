<script setup lang="ts">
import { ElButton, ElTabPane, ElTabs } from 'element-plus'
import 'element-plus/es/components/button/style/css'
import 'element-plus/es/components/tab-pane/style/css'
import 'element-plus/es/components/tabs/style/css'
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { analysisDimensions, analysisFailure } from '../api/analyses'
import { usePaperAnalysis } from '../library/usePaperAnalysis'

const route = useRoute()
const paperId = computed(() => {
  const id = Number(route.params.paperId)
  return Number.isSafeInteger(id) && id > 0 ? id : null
})
const { paper, history, current, loading, starting, loadingMore, hasMore, error, running,
  select, run, more, reload } = usePaperAnalysis(paperId)
const statusLabels = { running: '分析中', ready: '已完成', failed: '失败' }
const canAnalyse = computed(() => paper.value?.document?.parse_status === 'ready')
const dateLabel = (value: string) => new Date(value.endsWith('Z') || /[+-]\d\d:\d\d$/.test(value)
  ? value : `${value}Z`).toLocaleString('zh-CN', { hour12: false })
</script>

<template>
  <div class="stack">
    <header class="page-intro">
      <h1>AI 论文分析</h1>
      <p v-if="paper">{{ paper.title }}</p>
    </header>
    <div class="actions">
      <RouterLink class="action-link" :to="{ name: 'library' }">前往文献库</RouterLink>
      <RouterLink v-if="paper" class="action-link" :to="{ name: 'paper', params: { paperId: paper.id } }">查看题录</RouterLink>
      <ElButton v-if="canAnalyse" type="primary" :loading="starting" :disabled="loading || Boolean(running)"
        @click="run">{{ history.length ? '重新分析' : '开始分析' }}</ElButton>
    </div>
    <p v-if="!paperId" class="panel quiet-text">在文献库选择论文，点击「AI 分析」。</p>
    <p v-if="loading" role="status">正在载入分析历史…</p>
    <div v-if="error" class="panel" role="alert">
      <p class="form-error">{{ error }}</p><ElButton @click="reload">重新载入</ElButton>
    </div>
    <p v-if="paper && !canAnalyse" class="panel quiet-text">需要包含已提取文本的 PDF。扫描件和解析失败的文件暂无法分析。</p>
    <p v-if="running" role="status" class="quiet-text">正在分段分析。可离开本页，稍后查看历史结果。</p>

    <div v-if="history.length" class="analysis-grid">
      <section class="panel history">
        <h2>分析历史</h2>
        <ul>
          <li v-for="record in history" :key="record.id">
            <button type="button" :aria-pressed="current?.id === record.id" @click="select(record.id)">
              <strong>{{ dateLabel(record.created_at) }}</strong>
              <span>{{ statusLabels[record.status] }} · {{ record.provider === 'mock' ? 'Mock 演示' : record.model ?? '外部模型' }}</span>
            </button>
          </li>
        </ul>
        <ElButton v-if="hasMore" :loading="loadingMore" @click="more">查看更早记录</ElButton>
      </section>

      <section v-if="current" class="panel" aria-label="结构化分析结果">
        <p v-if="current.provider === 'mock'" class="mode">Mock 演示 · 关键词匹配原文引文</p>
        <p v-if="current.status === 'running'" class="quiet-text">此记录正在分析。</p>
        <p v-else-if="current.status === 'failed'" class="form-error">{{ analysisFailure(current.error_code) }}</p>
        <ElTabs v-else-if="current.result" :key="current.id">
          <ElTabPane v-for="[key, label] in analysisDimensions" :key="key" :label="label" :name="key">
            <p v-if="current.result[key] === '未提及'" class="quiet-text">未提及</p>
            <div v-else class="evidence">
              <blockquote v-for="(item, index) in current.result[key]" :key="index">
                <p>{{ item.quote }}</p>
                <RouterLink :to="{ name: 'reader', params: { paperId }, query: { page: item.page } }">
                  原文第 {{ item.page }} 页
                </RouterLink>
              </blockquote>
            </div>
          </ElTabPane>
        </ElTabs>
      </section>
    </div>
  </div>
</template>

<style scoped>
.analysis-grid { display: grid; grid-template-columns: minmax(175px, 240px) minmax(0, 1fr); gap: 16px; }
.history ul { list-style: none; padding: 0; margin: 10px 0; }
.history li + li { margin-top: 5px; }
.history button { display: grid; gap: 5px; width: 100%; border: 1px solid var(--line); border-radius: 8px; padding: 10px; text-align: left; font: inherit; cursor: pointer; background: #fff; color: var(--ink); }
.history button[aria-pressed="true"] { background: #edf2ff; border-color: #9bb4ea; }
.history span, .mode { color: var(--muted); font-size: .85rem; }
.evidence { display: grid; gap: 12px; }
blockquote { margin: 0; padding: 12px 15px; border-left: 3px solid var(--accent); background: #f5f7fb; overflow-wrap: anywhere; }
blockquote p { margin-bottom: 8px; line-height: 1.65; }
@media (max-width: 760px) { .analysis-grid { grid-template-columns: minmax(0, 1fr); } }
</style>
