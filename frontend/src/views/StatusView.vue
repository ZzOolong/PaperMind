<script setup lang="ts">
import BrandMark from '../components/BrandMark.vue'
import ConnectionStatus from '../components/ConnectionStatus.vue'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
</script>

<template>
  <main class="status-page stack">
    <BrandMark />
    <div class="page-intro">
      <h1>连接状态</h1>
      <p>检查 PaperMind 后端是否可用。</p>
    </div>
    <ConnectionStatus />
    <RouterLink :to="{ name: auth.user ? 'dashboard' : 'login' }">
      {{ auth.user ? '返回工作台' : '返回登录' }}
    </RouterLink>
  </main>
</template>

<style scoped>
.status-page { max-width: 600px; margin: 0 auto; padding: clamp(24px, 8vh, 76px) 18px; }
</style>
