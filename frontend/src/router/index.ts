import type { Pinia } from 'pinia'
import { createRouter, createWebHistory } from 'vue-router'
import type { Router, RouterHistory } from 'vue-router'
import { useAuthStore } from '../stores/auth'

export function createAppRouter(pinia: Pinia, history: RouterHistory = createWebHistory()) {
  const router = createRouter({
    history,
    routes: [
      { path: '/login', name: 'login', component: () => import('../views/LoginView.vue'),
        meta: { title: '登录', guest: true } },
      { path: '/register', name: 'register', component: () => import('../views/RegisterView.vue'),
        meta: { title: '注册', guest: true } },
      { path: '/status', name: 'status', component: () => import('../views/StatusView.vue'),
        meta: { title: '连接状态' } },
      {
        path: '/', component: () => import('../layouts/AppLayout.vue'), meta: { requiresAuth: true },
        children: [
          { path: '', alias: '/dashboard', name: 'dashboard',
            component: () => import('../views/DashboardView.vue'), meta: { title: '工作台' } },
          { path: 'library', name: 'library', component: () => import('../views/LibraryView.vue'),
            meta: { title: '文献库' } },
          { path: 'library/:paperId', name: 'paper', component: () => import('../views/PaperView.vue'),
            meta: { title: '文献详情' } },
          { path: 'reader/:paperId?', name: 'reader', component: () => import('../views/ReaderView.vue'),
            meta: { title: '阅读器' } },
          { path: 'analysis/:paperId?', name: 'analysis', component: () => import('../views/AnalysisView.vue'),
            meta: { title: '分析' } },
          { path: 'assistant', name: 'assistant', component: () => import('../views/AssistantView.vue'),
            meta: { title: '研究助手' } },
          { path: 'compare', name: 'compare', component: () => import('../views/CompareView.vue'),
            meta: { title: '文献对比' } },
          { path: 'notes', name: 'notes', component: () => import('../views/NotesView.vue'),
            meta: { title: '阅读笔记' } },
          { path: 'settings', name: 'settings', component: () => import('../views/SettingsView.vue'),
            meta: { title: '设置' } },
        ],
      },
      { path: '/:pathMatch(.*)*', redirect: { name: 'dashboard' } },
    ],
  })

  router.beforeEach(async (to) => {
    const auth = useAuthStore(pinia)
    if (to.meta.requiresAuth && !await auth.restore()) {
      return { name: 'login', query: to.name === 'dashboard' ? {} : { redirect: to.fullPath } }
    }
    if (to.meta.guest && !auth.restoreError && await auth.restore()) {
      return resolveLoginRedirect(router, to.query.redirect)
    }
  })

  router.afterEach((to) => {
    if (typeof document !== 'undefined') document.title = `${to.meta.title ?? '工作台'} · PaperMind`
  })
  return router
}

export function resolveLoginRedirect(router: Router, redirect: unknown) {
  if (typeof redirect === 'string' && redirect.startsWith('/')
    && !redirect.startsWith('//') && !redirect.includes('\\')) {
    const target = router.resolve(redirect)
    if (target.meta.requiresAuth) return target.fullPath
  }
  return { name: 'dashboard' }
}
