<script setup lang="ts">
import { ElButton, ElInput } from 'element-plus'
import 'element-plus/es/components/button/style/css'
import 'element-plus/es/components/input/style/css'
import { ref } from 'vue'
import { deleteClassification, saveClassification } from '../api/library'
import type { Classification, LibraryItem } from '../api/library'
import { errorMessage } from '../library/useLibrary'

const props = defineProps<{ kind: Classification; label: string; items: LibraryItem[] }>()
const emit = defineEmits<{ changed: [] }>()
const name = ref('')
const editing = ref<number>()
const pendingDelete = ref<number>()
const busy = ref(false)
const error = ref('')

async function save() {
  if (!name.value.trim() || busy.value) return
  busy.value = true
  error.value = ''
  try {
    await saveClassification(props.kind, name.value.trim(), editing.value)
    name.value = ''
    editing.value = undefined
    emit('changed')
  } catch (reason) {
    error.value = errorMessage(reason)
  } finally {
    busy.value = false
  }
}

async function remove(id: number) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    await deleteClassification(props.kind, id)
    if (editing.value === id) cancelEdit()
    pendingDelete.value = undefined
    emit('changed')
  } catch (reason) {
    error.value = errorMessage(reason)
  } finally {
    busy.value = false
  }
}

function edit(item: LibraryItem) {
  pendingDelete.value = undefined
  editing.value = item.id
  name.value = item.name
}

function cancelEdit() {
  editing.value = undefined
  name.value = ''
}
</script>

<template>
  <details class="panel classification">
    <summary>管理{{ label }}</summary>
    <form class="classification-form" @submit.prevent="save">
      <ElInput v-model="name" :maxlength="80" :aria-label="label + '名称'" :placeholder="label + '名称'" />
      <ElButton type="primary" native-type="submit" :disabled="!name.trim()" :loading="busy">
        {{ editing === undefined ? '新建' : '保存' }}
      </ElButton>
      <ElButton v-if="editing !== undefined" :disabled="busy" @click="cancelEdit">取消改名</ElButton>
    </form>
    <p v-if="error" class="form-error" role="alert">{{ error }}</p>
    <ul v-if="items.length">
      <li v-for="item in items" :key="item.id">
        <span>{{ item.name }}</span>
        <template v-if="pendingDelete === item.id">
          <ElButton type="danger" size="small" :disabled="busy" @click="remove(item.id)">确认删除</ElButton>
          <ElButton size="small" :disabled="busy" @click="pendingDelete = undefined">取消</ElButton>
        </template>
        <template v-else>
          <ElButton size="small" :disabled="busy" @click="edit(item)">改名</ElButton>
          <ElButton size="small" :disabled="busy" @click="pendingDelete = item.id">删除</ElButton>
        </template>
      </li>
    </ul>
    <p v-else class="quiet-text">暂无{{ label }}。</p>
  </details>
</template>

<style scoped>
summary { cursor: pointer; font-weight: 650; }
.classification-form { display: flex; flex-wrap: wrap; gap: 8px; margin: 14px 0 10px; }
.classification-form .el-input { flex: 1 1 150px; }
.el-button + .el-button { margin-left: 0; }
ul { list-style: none; padding: 0; margin: 0; }
li { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; padding: 7px 0; border-top: 1px solid var(--line); }
li span { flex: 1 1 100px; overflow-wrap: anywhere; }
</style>
