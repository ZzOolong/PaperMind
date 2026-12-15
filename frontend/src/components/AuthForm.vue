<script setup lang="ts">
import { ElAlert, ElButton, ElInput } from 'element-plus'
import 'element-plus/es/components/alert/style/css'
import 'element-plus/es/components/button/style/css'
import 'element-plus/es/components/input/style/css'
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ApiError } from '../api/client'
import { resolveLoginRedirect } from '../router'
import { useAuthStore } from '../stores/auth'
import BrandMark from './BrandMark.vue'

const props = defineProps<{ mode: 'login' | 'register' }>()
const auth = useAuthStore()
const router = useRouter()
const route = useRoute()
const email = ref('')
const password = ref('')
const confirmation = ref('')
const submitted = ref(false)
const error = ref('')
const registering = computed(() => props.mode === 'register')
const title = computed(() => registering.value ? '创建账户' : '登录 PaperMind')
const notice = computed(() => {
  if (registering.value) return ''
  if (route.query.registered === '1') return '注册成功，请使用新账户登录。'
  if (route.query.expired === '1') return '会话已失效，请重新登录。'
  return auth.restoreError
})

async function submit() {
  if (submitted.value) return
  error.value = ''
  if (registering.value && password.value !== confirmation.value) {
    error.value = '两次输入的密码不一致。'
    return
  }

  submitted.value = true
  try {
    const credentials = { email: email.value.trim(), password: password.value }
    const redirect = route.query.redirect
    if (registering.value) {
      await auth.register(credentials)
      await router.replace({ name: 'login', query: { registered: '1', redirect } })
    } else {
      await auth.signIn(credentials)
      await router.replace(resolveLoginRedirect(router, redirect))
    }
  } catch (reason) {
    error.value = reason instanceof ApiError ? reason.message : '操作失败，请稍后重试。'
  } finally {
    submitted.value = false
  }
}
</script>

<template>
  <main class="auth-shell">
    <div class="auth-card">
      <BrandMark />
      <header class="page-intro">
        <h1>{{ title }}</h1>
        <p>{{ registering ? '创建账户以访问你的研究工作台。' : '使用账户访问你的研究工作台。' }}</p>
      </header>
      <ElAlert v-if="notice && !error" :title="notice" type="info" :closable="false" show-icon />
      <form class="auth-form" @submit.prevent="submit">
        <div class="field">
          <label for="auth-email">邮箱</label>
          <ElInput id="auth-email" v-model="email" name="email" type="email" autocomplete="username"
            placeholder="name@example.com" maxlength="254" size="large" required />
        </div>
        <div class="field">
          <label for="auth-password">密码</label>
          <ElInput id="auth-password" v-model="password" name="password" type="password"
            :autocomplete="registering ? 'new-password' : 'current-password'"
            :minlength="registering ? 12 : 1" :maxlength="128"
            :aria-describedby="registering ? 'password-help' : undefined" size="large" show-password required />
          <small v-if="registering" id="password-help">使用 12 至 128 个字符。</small>
        </div>
        <div v-if="registering" class="field">
          <label for="auth-confirmation">确认密码</label>
          <ElInput id="auth-confirmation" v-model="confirmation" type="password"
            autocomplete="new-password" :maxlength="128" size="large" required />
        </div>
        <div v-if="error" role="alert">
          <ElAlert :title="error" type="error" :closable="false" show-icon />
        </div>
        <ElButton type="primary" native-type="submit" size="large" :loading="submitted">
          {{ registering ? '注册' : '登录' }}
        </ElButton>
      </form>
      <footer class="auth-footer">
        <span>
          {{ registering ? '已有账户？' : '还没有账户？' }}
          <RouterLink :to="{ name: registering ? 'login' : 'register', query: { redirect: route.query.redirect } }">
            {{ registering ? '登录' : '注册' }}
          </RouterLink>
        </span>
        <RouterLink :to="{ name: 'status' }">连接状态</RouterLink>
      </footer>
    </div>
  </main>
</template>

<style scoped>
.auth-shell {
  min-height: 100vh;
  min-height: 100dvh;
  display: grid;
  place-items: center;
  padding: 28px 16px;
  background: radial-gradient(ellipse at 25% 5%, #e4edff, transparent 48%), #f5f7fb;
}
.auth-card {
  width: min(100%, 448px);
  padding: clamp(22px, 5vw, 37px);
  background: #fff;
  border: 1px solid var(--line);
  border-radius: 18px;
  box-shadow: 0 16px 46px #253d6210;
  display: grid;
  gap: 24px;
}
.auth-card h1 { font-size: 1.85rem; }
.auth-form { display: grid; gap: 17px; }
.field { display: grid; gap: 6px; }
.field label { font-size: .9rem; font-weight: 600; }
.field small, .auth-footer { color: var(--muted); font-size: .83rem; }
.auth-footer { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 10px; }
</style>
