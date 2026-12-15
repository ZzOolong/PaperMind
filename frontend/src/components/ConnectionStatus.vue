<script setup lang="ts">
import { Refresh } from '@element-plus/icons-vue'
import { ElButton } from 'element-plus'
import 'element-plus/es/components/button/style/css'
import { onMounted } from 'vue'
import { useHealthStore } from '../stores/health'

const health = useHealthStore()
const title = {
  checking: '正在检查连接',
  online: '后端服务已连接',
  unavailable: '无法连接后端',
} as const

onMounted(() => void health.refresh())
</script>

<template>
  <section class="panel connection" aria-label="服务连接">
    <div>
      <h2>服务连接</h2>
      <p role="status" :class="health.status"><span aria-hidden="true" />{{ title[health.status] }}</p>
    </div>
    <ElButton :icon="Refresh" :loading="health.status === 'checking'" @click="health.refresh()">
      重新检查
    </ElButton>
  </section>
</template>

<style scoped>
.connection { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 14px; }
.connection p { display: flex; align-items: center; gap: 7px; margin-top: 8px; color: var(--muted); font-size: .88rem; }
.connection p span { background: currentColor; border-radius: 50%; width: 7px; height: 7px; }
.connection .online { color: #187653; }
.connection .unavailable { color: #a43538; }
</style>
