<script setup lang="ts">
import { ElButton, ElInput } from 'element-plus'
import 'element-plus/es/components/button/style/css'
import 'element-plus/es/components/input/style/css'
import { computed, onMounted, ref } from 'vue'
import { getLibrary } from '../api/library'
import type { Paper } from '../api/library'
import { askChat, createChat, getChat, getChats } from '../api/rag'
import type { ChatSession, ChatTurn } from '../api/rag'
import { errorMessage } from '../library/useLibrary'

const sessions = ref<ChatSession[]>([])
const conversation = ref<ChatSession>()
const turns = ref<ChatTurn[]>([])
const moreTurns = ref(false)
const moreSessions = ref(false)
const creating = ref(false)
const sending = ref(false)
const loading = ref(false)
const browsing = ref(false)
const error = ref('')
const question = ref('')
const search = ref('')
const papers = ref<Paper[]>([])
const selected = ref<Record<number, string>>({})
const selectedEntries = computed(() => Object.entries(selected.value))
const page = ref(1)
const pageCount = ref(1)
let viewRequest = 0

async function run(action: () => Promise<void>) {
  error.value = ''
  try { await action() } catch (reason) { error.value = errorMessage(reason) }
}

async function listSessions(more = false) {
  await run(async () => {
    const records = await getChats(more ? sessions.value.at(-1)?.id : undefined)
    sessions.value = more ? [...sessions.value, ...records] : records
    moreSessions.value = records.length === 30
  })
}

async function listPapers(next = 1) {
  if (browsing.value) return
  browsing.value = true
  await run(async () => {
    const result = await getLibrary({ q: search.value.trim(), page: next })
    papers.value = result.items
    page.value = result.page
    pageCount.value = Math.max(1, Math.ceil(result.total / result.page_size))
  })
  browsing.value = false
}

function choose(paper: Paper, checked: boolean) {
  if (checked) selected.value[paper.id] = paper.title
  else delete selected.value[paper.id]
}

async function open(id: number, earlier = false) {
  const request = ++viewRequest
  loading.value = true
  if (!earlier) {
    conversation.value = undefined
    turns.value = []
    question.value = ''
  }
  await run(async () => {
    const data = await getChat(id, earlier ? turns.value[0]?.number : undefined)
    if (request !== viewRequest) return
    conversation.value = data
    turns.value = earlier ? [...data.turns, ...turns.value] : data.turns
    moreTurns.value = data.turns.length === 50
  })
  if (request === viewRequest) loading.value = false
}

async function start() {
  if (creating.value || !selectedEntries.value.length) return
  creating.value = true
  await run(async () => {
    const chat = await createChat(selectedEntries.value.map(([id]) => Number(id)))
    sessions.value.unshift(chat)
    selected.value = {}
    await open(chat.id)
  })
  creating.value = false
}

async function send() {
  const id = conversation.value?.id
  const text = question.value.trim()
  if (!id || text.length < 2 || sending.value || loading.value) return
  sending.value = true
  await run(async () => {
    const answer = await askChat(id, text)
    if (conversation.value?.id === id) {
      turns.value.push(answer)
      question.value = ''
    }
  })
  sending.value = false
}

onMounted(async () => {
  await listSessions()
  await listPapers()
})
</script>

<template>
  <div class="stack">
    <header class="page-intro"><h1>研究助手</h1><p>选择已解析的论文，提问后可沿引用回查原文。</p></header>
    <p v-if="error" class="panel form-error" role="alert">{{ error }}</p>
    <div class="chat-grid">
      <aside class="stack">
        <section class="panel stack">
          <h2>新建会话</h2>
          <form class="actions" @submit.prevent="listPapers()">
            <ElInput v-model="search" aria-label="搜索论文" placeholder="搜索论文" maxlength="200" />
            <ElButton native-type="submit" :loading="browsing">搜索</ElButton>
          </form>
          <div class="papers">
            <label v-for="paper in papers" :key="paper.id">
              <input type="checkbox" :checked="Boolean(selected[paper.id])"
                :disabled="paper.document?.parse_status !== 'ready' || (selectedEntries.length >= 10 && !selected[paper.id])"
                @change="choose(paper, ($event.target as HTMLInputElement).checked)">
              <span>{{ paper.title }}<small v-if="paper.document?.parse_status !== 'ready'"> · 暂无可检索文本</small></span>
            </label>
            <p v-if="!papers.length" class="quiet-text">暂无论文，请先在文献库上传 PDF。</p>
          </div>
          <div v-if="pageCount > 1" class="actions">
            <ElButton size="small" :disabled="page === 1 || browsing" @click="listPapers(page - 1)">上一页</ElButton>
            <ElButton size="small" :disabled="page >= pageCount || browsing" @click="listPapers(page + 1)">下一页</ElButton>
          </div>
          <div v-if="selectedEntries.length" class="actions">
            <ElButton v-for="[id, title] in selectedEntries" :key="id" size="small" @click="delete selected[Number(id)]">
              移除 {{ title }}
            </ElButton>
          </div>
          <ElButton type="primary" :loading="creating" :disabled="!selectedEntries.length || sending" @click="start">创建会话</ElButton>
        </section>
        <section class="panel stack">
          <h2>聊天历史</h2>
          <div class="session-list" aria-label="聊天历史">
            <button v-for="session in sessions" :key="session.id" type="button"
              :aria-pressed="conversation?.id === session.id" :disabled="sending"
              @click="open(session.id)">{{ session.title }}</button>
          </div>
          <ElButton v-if="moreSessions" @click="listSessions(true)">更早会话</ElButton>
        </section>
      </aside>
      <section class="panel stack conversation">
        <p v-if="loading && !conversation" role="status">正在加载聊天记录…</p>
        <p v-else-if="!conversation" class="quiet-text">创建会话或打开一段历史对话。</p>
        <template v-else>
          <h2>{{ conversation.title }}</h2>
          <ul class="scope" aria-label="检索范围">
            <li v-for="paper in conversation.papers" :key="paper.document_id">
              {{ paper.title }}{{ paper.available ? '' : '（已移除）' }}
            </li>
          </ul>
          <ElButton v-if="moreTurns" :loading="loading" @click="open(conversation.id, true)">更早消息</ElButton>
          <article v-for="turn in turns" :key="turn.number" class="turn">
            <h3>{{ turn.question }}</h3>
            <p class="answer">{{ turn.answer }}</p>
            <small v-if="turn.provider === 'mock'" class="quiet-text">Mock 演示</small>
            <div v-if="turn.citations.length" class="citations" aria-label="原文引用">
              <div v-for="(citation, index) in turn.citations" :key="index" class="citation">
                <RouterLink v-if="citation.available"
                  :to="{ name: 'reader', params: { paperId: citation.paper_id }, query: { page: citation.page_number } }">
                  {{ citation.source_id }} · {{ citation.title }} · 第 {{ citation.page_number }} 页
                </RouterLink>
                <span v-else>{{ citation.source_id }} · {{ citation.title }}（原文已移除）</span>
                <p>{{ citation.quote }}</p>
              </div>
            </div>
          </article>
          <form class="stack" @submit.prevent="send">
            <ElInput v-model="question" type="textarea" :rows="3" maxlength="2000" show-word-limit
              aria-label="问题" placeholder="例如：论文采用了哪些评价指标？" :disabled="sending" />
            <ElButton type="primary" native-type="submit" :loading="sending"
              :disabled="question.trim().length < 2 || loading || conversation.papers.some(p => !p.available)">
              {{ sending ? '正在检索原文' : '发送问题' }}
            </ElButton>
          </form>
        </template>
      </section>
    </div>
  </div>
</template>

<style scoped>
.chat-grid { display: grid; grid-template-columns: minmax(225px, 310px) minmax(0, 1fr); gap: 16px; align-items: start; }
.papers { display: grid; gap: 9px; max-height: 270px; overflow: auto; }
.papers label { grid-template-columns: auto minmax(0, 1fr); align-items: baseline; }
.papers small, .citation p { color: var(--muted); }
.session-list { display: grid; gap: 6px; }
.session-list button { background: white; color: var(--ink); padding: 8px; border: 1px solid var(--line); border-radius: 8px; text-align: left; cursor: pointer; overflow-wrap: anywhere; }
.session-list button[aria-pressed="true"] { background: #edf2ff; }
.scope { margin: 0; padding-inline-start: 20px; color: var(--muted); }
.turn { display: grid; gap: 8px; border-block-start: 1px solid var(--line); padding-block-start: 10px; overflow-wrap: anywhere; }
.turn h3 { margin: 0; font-size: 1rem; }
.answer { white-space: pre-wrap; line-height: 1.65; }
.citations { display: grid; gap: 6px; }
.citation { border: 1px solid var(--line); border-radius: 8px; padding: 9px; background: #f5f7fb; }
.citation p { margin-top: 4px; }
@media (max-width: 780px) { .chat-grid { grid-template-columns: minmax(0, 1fr); } }
</style>
