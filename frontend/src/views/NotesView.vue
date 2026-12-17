<script setup lang="ts">
import { ElButton, ElInput } from 'element-plus'
import 'element-plus/es/components/button/style/css'
import 'element-plus/es/components/input/style/css'
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { getClassification, getPaper } from '../api/library'
import type { LibraryItem } from '../api/library'
import { deleteNote, exportNotes, getNotes, saveNote } from '../api/research'
import type { Note, NoteInput } from '../api/research'
import { errorMessage } from '../library/useLibrary'

const route = useRoute()
const notes = ref<Note[]>([])
const tags = ref<LibraryItem[]>([])
const favorites = ref(false)
const tag = ref<number>()
const loading = ref(false)
const more = ref(false)
const busy = ref(false)
const error = ref('')
const editing = ref<number>()
const removeId = ref<number>()
const target = ref<{ id: number; title: string; pages?: number }>()
const input = ref<NoteInput>({ title: '', content: '', page_number: null, favorite: false, tag_ids: [] })
let listVersion = 0

const chosenPaper = computed(() => {
  const id = Number(route.query.paperId)
  return Number.isSafeInteger(id) && id > 0 ? id : undefined
})
const filters = computed(() => ({ paper_id: chosenPaper.value,
  favorite: favorites.value || undefined, tag_id: tag.value }))

async function run(action: () => Promise<void>) {
  error.value = ''
  try { await action() } catch (reason) { error.value = errorMessage(reason) }
}

async function refresh(earlier = false, clearError = true) {
  const version = ++listVersion
  loading.value = true
  if (clearError) error.value = ''
  try {
    const records = await getNotes({ ...filters.value, before_id: earlier ? notes.value.at(-1)?.id : undefined })
    if (version === listVersion) {
      notes.value = earlier ? [...notes.value, ...records] : records
      more.value = records.length === 30
    }
  } catch (reason) {
    if (version === listVersion) error.value = errorMessage(reason)
  } finally {
    if (version === listVersion) loading.value = false
  }
}

function closeEditor() {
  editing.value = undefined
  target.value = undefined
}

watch(filters, () => { void refresh() }, { immediate: true })
watch([chosenPaper, () => route.query.page], ([id, page], _previous, onCleanup) => {
  closeEditor()
  if (!id) return
  let active = true
  onCleanup(() => { active = false })
  void run(async () => {
    const paper = await getPaper(id)
    if (!active) return
    const number = Number(page)
    const pages = paper.document?.page_count ?? undefined
    target.value = { id, title: paper.title, pages }
    input.value = { title: '', content: '', favorite: false, tag_ids: [],
      page_number: pages && Number.isSafeInteger(number) && number >= 1 && number <= pages ? number : null }
  })
}, { immediate: true })

async function edit(note: Note) {
  await run(async () => {
    const paper = await getPaper(note.paper_id)
    target.value = { id: note.paper_id, title: paper.title, pages: paper.document?.page_count ?? undefined }
    editing.value = note.id
    input.value = { title: note.title, content: note.content, favorite: note.favorite,
      page_number: note.page_number, tag_ids: note.tags.map(item => item.id) }
  })
}

async function submit() {
  if (!target.value || busy.value) return
  busy.value = true
  await run(async () => {
    const value = { ...input.value, page_number: input.value.page_number || null }
    await saveNote(target.value!.id, value, editing.value)
    closeEditor()
    await refresh(false, false)
  })
  busy.value = false
}

async function remove(id: number) {
  if (busy.value) return
  busy.value = true
  await run(async () => {
    await deleteNote(id)
    if (editing.value === id) closeEditor()
    removeId.value = undefined
    await refresh(false, false)
  })
  busy.value = false
}

onMounted(() => { void run(async () => { tags.value = await getClassification('tags') }) })
</script>

<template>
  <div class="stack">
    <header class="page-intro"><h1>阅读笔记</h1><p>按论文和 PDF 页码整理你的阅读记录。</p></header>
    <p v-if="error" class="panel form-error" role="alert">{{ error }}</p>
    <div class="panel actions">
      <RouterLink class="action-link" :to="{ name: 'library' }">从文献库添加笔记</RouterLink>
      <RouterLink v-if="chosenPaper" class="action-link" :to="{ name: 'notes' }">全部笔记</RouterLink>
      <label>标签
        <select v-model="tag"><option :value="undefined">全部标签</option>
          <option v-for="item in tags" :key="item.id" :value="item.id">{{ item.name }}</option>
        </select>
      </label>
      <label class="check"><input v-model="favorites" type="checkbox">仅收藏</label>
      <ElButton @click="run(() => exportNotes(filters))">导出 Markdown</ElButton>
    </div>

    <section v-if="target" class="panel stack">
      <h2>{{ editing ? '编辑笔记' : '新建笔记' }} · {{ target.title }}</h2>
      <form class="stack" @submit.prevent="submit">
        <label>笔记标题<ElInput v-model="input.title" maxlength="150" required /></label>
        <label v-if="target.pages">PDF 页码
          <input v-model.number="input.page_number" type="number" min="1" :max="target.pages" placeholder="可留空">
        </label>
        <label>笔记内容<ElInput v-model="input.content" type="textarea" :rows="6" maxlength="30000" required /></label>
        <label class="check"><input v-model="input.favorite" type="checkbox">收藏这条笔记</label>
        <fieldset v-if="tags.length">
          <legend>标签</legend>
          <div class="actions"><label v-for="item in tags" :key="item.id" class="check">
            <input v-model="input.tag_ids" type="checkbox" :value="item.id">{{ item.name }}
          </label></div>
        </fieldset>
        <div class="actions">
          <ElButton type="primary" native-type="submit" :loading="busy"
            :disabled="!input.title.trim() || !input.content.trim()">保存笔记</ElButton>
          <ElButton :disabled="busy" @click="closeEditor">取消</ElButton>
        </div>
      </form>
    </section>

    <p v-if="loading && !notes.length" role="status">正在加载笔记…</p>
    <p v-else-if="!notes.length" class="panel quiet-text">暂无符合条件的笔记。</p>
    <article v-for="note in notes" :key="note.id" class="panel stack">
      <h2>{{ note.title }}{{ note.favorite ? ' · 已收藏' : '' }}</h2>
      <p class="quiet-text">{{ note.paper_title }}{{ note.tags.length ? ' · ' + note.tags.map(t => t.name).join('、') : '' }}</p>
      <p class="note-body">{{ note.content }}</p>
      <div class="actions">
        <RouterLink v-if="note.page_number" :to="{ name: 'reader', params: { paperId: note.paper_id },
          query: { page: note.page_number } }">打开 PDF 第 {{ note.page_number }} 页</RouterLink>
        <ElButton :disabled="busy" @click="edit(note)">编辑</ElButton>
        <ElButton v-if="removeId !== note.id" :disabled="busy" @click="removeId = note.id">删除</ElButton>
        <template v-else>
          <ElButton type="danger" :disabled="busy" @click="remove(note.id)">确认删除此笔记</ElButton>
          <ElButton :disabled="busy" @click="removeId = undefined">保留</ElButton>
        </template>
      </div>
    </article>
    <ElButton v-if="more" :loading="loading" @click="refresh(true)">查看更多</ElButton>
  </div>
</template>

<style scoped>
.check { display: inline-flex; align-items: center; gap: 5px; }
.note-body { white-space: pre-wrap; overflow-wrap: anywhere; }
fieldset { border: 1px solid var(--line); border-radius: 8px; margin: 0; }
</style>
