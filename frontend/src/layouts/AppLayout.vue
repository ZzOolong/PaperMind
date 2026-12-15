<script setup lang="ts">
import { Close, Expand, SwitchButton } from '@element-plus/icons-vue'
import { ElButton } from 'element-plus'
import 'element-plus/es/components/button/style/css'
import { nextTick, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import BrandMark from '../components/BrandMark.vue'
import { useAuthStore } from '../stores/auth'
import { workspaceNavigation } from './navigation'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
const navigationOpen = ref(false)
const page = ref<HTMLElement | null>(null)
const navigationToggle = ref<HTMLButtonElement | null>(null)

watch(() => route.path, async () => {
  navigationOpen.value = false
  await nextTick()
  page.value?.focus()
})

async function closeNavigation() {
  navigationOpen.value = false
  await nextTick()
  navigationToggle.value?.focus()
}

function signOut() {
  auth.signOut()
  void router.replace({ name: 'login' })
}
</script>

<template>
  <div class="workspace" @keydown.esc="navigationOpen && closeNavigation()">
    <a class="skip" href="#workspace-content">跳转到内容</a>
    <aside id="workspace-nav" class="sidebar" :class="{ 'is-open': navigationOpen }">
      <RouterLink :to="{ name: 'dashboard' }" class="logo"><BrandMark /></RouterLink>
      <nav aria-label="工作区导航">
        <RouterLink v-for="item in workspaceNavigation" :key="item.name" :to="{ name: item.name }"
          class="nav-item" exact-active-class="active" @click="navigationOpen = false">
          <component :is="item.icon" aria-hidden="true" />
          {{ item.label }}
        </RouterLink>
      </nav>
    </aside>
    <header class="topbar">
      <div class="topbar-start">
        <button ref="navigationToggle" type="button" class="mobile-toggle" aria-controls="workspace-nav"
          :aria-expanded="navigationOpen" :aria-label="navigationOpen ? '关闭导航' : '打开导航'"
          @click="navigationOpen = !navigationOpen">
          <Close v-if="navigationOpen" aria-hidden="true" /><Expand v-else aria-hidden="true" />
        </button>
        <span class="location">{{ route.meta.title }}</span>
      </div>
      <div class="identity">
        <span class="account" :title="auth.user?.email">{{ auth.user?.email }}</span>
        <ElButton :icon="SwitchButton" @click="signOut">退出登录</ElButton>
      </div>
    </header>
    <main id="workspace-content" ref="page" class="workspace-content" tabindex="-1">
      <RouterView />
    </main>
  </div>
</template>

<style scoped>
.workspace { min-height: 100vh; display: grid; grid-template-columns: 224px minmax(0, 1fr); grid-template-rows: 64px 1fr; }
.sidebar { grid-row: 1 / span 2; border-right: 1px solid var(--line); background: #fff; padding: 23px 14px; }
.logo { display: inline-block; margin: 0 0 29px 10px; }
.logo:hover { text-decoration: none; }
nav { display: grid; gap: 5px; }
.nav-item { display: flex; align-items: center; gap: 11px; min-height: 43px; padding: 9px 12px; border-radius: 8px; color: var(--muted); font-size: .92rem; }
.nav-item svg { width: 18px; height: 18px; }
.nav-item:hover { background: #f4f7fd; text-decoration: none; }
.nav-item.active { color: #23499c; background: #eaf0ff; font-weight: 650; }
.topbar { display: flex; align-items: center; justify-content: space-between; gap: 12px; background: #fff; border-bottom: 1px solid var(--line); padding: 0 clamp(14px, 3vw, 36px); }
.topbar-start, .identity { display: flex; align-items: center; gap: 12px; min-width: 0; }
.location { white-space: nowrap; font-weight: 650; }
.account { min-width: 0; max-width: 35vw; font-size: .85rem; color: var(--muted); overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.workspace-content { width: 100%; max-width: 1360px; padding: clamp(18px, 4vw, 44px); margin-inline: auto; min-width: 0; }
.workspace-content:focus { outline: none; }
.mobile-toggle { display: none; }
.skip { position: absolute; left: 12px; top: 6px; transform: translateY(-200%); padding: 8px; background: #fff; z-index: 3; }
.skip:focus { transform: none; }

@media (max-width: 760px) {
  .workspace { grid-template-columns: minmax(0, 1fr); grid-template-rows: auto auto 1fr; }
  .topbar { grid-row: 1; min-height: 60px; }
  .sidebar { grid-row: 2; display: none; border-right: 0; border-bottom: 1px solid var(--line); padding: 12px 14px; }
  .sidebar.is-open { display: block; }
  .logo { margin: 3px 0 8px 10px; }
  .mobile-toggle { display: grid; place-items: center; width: 36px; height: 36px; padding: 8px; color: var(--ink); background: #fff; border: 1px solid var(--line); border-radius: 8px; cursor: pointer; }
  .mobile-toggle svg { width: 18px; height: 18px; }
}
@media (max-width: 420px) { .account { display: none; } }
</style>
