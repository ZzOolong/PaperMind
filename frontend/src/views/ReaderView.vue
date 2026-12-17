<script setup lang="ts">
import { ArrowLeft, ArrowRight, Minus, Plus } from '@element-plus/icons-vue'
import { ElButton } from 'element-plus'
import 'element-plus/es/components/button/style/css'
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { parseMessage } from '../api/library'
import { usePdfReader } from '../library/usePdfReader'

const route = useRoute()
const paperId = computed(() => {
  const id = Number(route.params.paperId)
  return Number.isSafeInteger(id) && id > 0 ? id : null
})
const { paper, pdf, canvas, page, pageInput, zoom, loading, rendering, error, renderError, progress,
  goTo, changeZoom } = usePdfReader(paperId, computed(() => Number(route.query.page)))
</script>

<template>
  <div class="stack reader">
    <div class="actions">
      <RouterLink :to="{ name: 'library' }">返回文献库</RouterLink>
      <RouterLink v-if="paper" :to="{ name: 'paper', params: { paperId: paper.id } }">查看题录</RouterLink>
      <RouterLink v-if="paper && pdf" :to="{ name: 'notes', query: { paperId: paper.id, page } }">本页笔记</RouterLink>
    </div>
    <header class="page-intro">
      <h1>{{ paper?.title ?? '阅读器' }}</h1>
      <p v-if="paper?.document && paper.document.parse_status !== 'ready'">{{ parseMessage(paper.document) }}</p>
    </header>
    <p v-if="loading" role="status">正在打开 PDF…</p>
    <p v-if="error" class="form-error" role="alert">{{ error }}</p>
    <section v-if="!loading && !error && !pdf" class="panel quiet-text">
      {{ paper ? '这篇文献未附 PDF。' : '从文献库选择一篇带 PDF 的论文开始阅读。' }}
    </section>
    <section v-if="pdf" class="viewer" aria-label="PDF 阅读器">
      <div class="toolbar">
        <ElButton :icon="ArrowLeft" :disabled="page <= 1" @click="goTo(page - 1)">上一页</ElButton>
        <form class="page-form" @submit.prevent="goTo(Number(pageInput))">
          <label for="reader-page">页码</label>
          <input id="reader-page" v-model="pageInput" inputmode="numeric" type="number"
            min="1" :max="pdf.numPages" step="1" required>
          <span>/ {{ pdf.numPages }}</span>
          <ElButton native-type="submit">跳转</ElButton>
        </form>
        <ElButton :icon="ArrowRight" :disabled="page >= pdf.numPages" @click="goTo(page + 1)">下一页</ElButton>
        <div class="zoom" aria-label="缩放">
          <ElButton :icon="Minus" aria-label="缩小" :disabled="zoom <= 50" @click="changeZoom(zoom - 25)" />
          <output>{{ zoom }}%</output>
          <ElButton :icon="Plus" aria-label="放大" :disabled="zoom >= 250" @click="changeZoom(zoom + 25)" />
        </div>
      </div>
      <div class="reader-status" role="status">
        {{ rendering ? '正在绘制页面…' : progress }}
      </div>
      <p v-if="renderError" class="form-error" role="alert">{{ renderError }}</p>
      <div class="page-area" tabindex="0" aria-label="PDF 页面区域">
        <canvas ref="canvas" :aria-label="`PDF 第 ${page} 页`"></canvas>
      </div>
    </section>
  </div>
</template>

<style scoped>
.reader h1 { overflow-wrap: anywhere; }
.viewer { background: #fff; border: 1px solid var(--line); border-radius: 14px; overflow: hidden; }
.toolbar { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; padding: 12px; }
.toolbar .el-button { margin-left: 0; }
.toolbar label { display: inline; }
.page-form, .zoom { display: flex; align-items: center; gap: 7px; }
.page-form input { width: 65px; min-height: 32px; }
.zoom { margin-left: auto; }
.reader-status { min-height: 24px; padding-inline: 12px; color: var(--muted); font-size: .84rem; }
.page-area { overflow: auto; max-height: 72vh; min-height: 220px; padding: 15px; background: #e7edf5; }
canvas { display: block; margin: 0 auto; background: #fff; box-shadow: 0 3px 12px #15274524; }
</style>
