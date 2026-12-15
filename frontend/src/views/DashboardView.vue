<script setup lang="ts">
import { ArrowRight } from '@element-plus/icons-vue'
import ConnectionStatus from '../components/ConnectionStatus.vue'
import { researchNavigation } from '../layouts/navigation'
</script>

<template>
  <div class="stack dashboard">
    <section class="hero">
      <div class="page-intro">
        <h1>研究工作台</h1>
        <p>从文献库开始，进入阅读、分析和对比。</p>
        <RouterLink class="primary-link" :to="{ name: 'library' }">
          打开文献库 <ArrowRight aria-hidden="true" />
        </RouterLink>
      </div>
    </section>
    <section class="stack" aria-labelledby="workspace-modules">
      <h2 id="workspace-modules">研究模块</h2>
      <div class="module-grid">
        <RouterLink v-for="item in researchNavigation" :key="item.name" :to="{ name: item.name }" class="panel module">
          <span class="module-icon"><component :is="item.icon" aria-hidden="true" /></span>
          <div><h3>{{ item.label }}</h3><p class="quiet-text">{{ item.description }}</p></div>
          <ArrowRight class="module-arrow" aria-hidden="true" />
        </RouterLink>
      </div>
    </section>
    <ConnectionStatus />
  </div>
</template>

<style scoped>
.dashboard { gap: 26px; }
.hero {
  padding: clamp(20px, 5vw, 43px);
  border: 1px solid #d9e5fa;
  border-radius: 16px;
  background: radial-gradient(ellipse at right top, #d9e7ff, transparent 70%), #edf3ff;
}
.hero .page-intro { justify-items: start; }
.primary-link {
  display: inline-flex; align-items: center; gap: 8px; margin-top: 14px; padding: 10px 14px;
  border-radius: 8px; background: var(--accent); color: #fff; font-size: .9rem; font-weight: 600;
}
.primary-link:hover { background: #23499c; text-decoration: none; }
.primary-link svg { width: 15px; height: 15px; }
.module-grid { display: grid; gap: 12px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 230px), 1fr)); }
.module { display: flex; align-items: center; gap: 12px; padding: 15px; color: var(--ink); }
.module:hover { border-color: #9bb4ea; text-decoration: none; }
.module h3 { margin: 0 0 3px; font-size: .95rem; }
.module p { font-size: .81rem; }
.module-icon { flex: 0 0 36px; height: 36px; display: grid; place-items: center; border-radius: 9px; background: #edf2ff; color: var(--accent); }
.module-icon svg { width: 19px; height: 19px; }
.module-arrow { width: 14px; height: 14px; flex: 0 0 14px; margin-left: auto; color: var(--muted); }
</style>
