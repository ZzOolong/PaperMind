import { createPinia } from 'pinia'
import { createApp } from 'vue'
import 'element-plus/theme-chalk/base.css'
import App from './App.vue'
import { subscribeUnauthorized } from './api/client'
import { createAppRouter } from './router'
import { useAuthStore } from './stores/auth'
import './styles/theme.css'

const pinia = createPinia()
const router = createAppRouter(pinia)

subscribeUnauthorized(() => {
  useAuthStore(pinia).signOut()
  const current = router.currentRoute.value
  if (current.meta.requiresAuth) {
    void router.replace({ name: 'login', query: { redirect: current.fullPath, expired: '1' } })
  }
})

createApp(App).use(pinia).use(router).mount('#app')
