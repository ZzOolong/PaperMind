<script setup lang="ts">
import ConnectionStatus from '../components/ConnectionStatus.vue'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
</script>

<template>
  <div class="stack">
    <header class="page-intro">
      <h1>设置</h1>
      <p>查看当前账户与服务连接。</p>
    </header>
    <section class="panel" aria-labelledby="account-heading">
      <h2 id="account-heading">当前账户</h2>
      <dl><dt>邮箱</dt><dd>{{ auth.user?.email }}</dd></dl>
    </section>
    <ConnectionStatus />
  </div>
</template>

<style scoped>
dl { display: grid; grid-template-columns: auto minmax(0, 1fr); gap: 15px; margin: 14px 0 0; }
dt { color: var(--muted); }
dd { margin: 0; overflow-wrap: anywhere; }
</style>
