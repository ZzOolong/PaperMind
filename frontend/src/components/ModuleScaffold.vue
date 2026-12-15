<script setup lang="ts">
defineProps<{
  title: string
  description: string
  emptyTitle: string
  emptyDescription: string
}>()
</script>

<template>
  <div class="stack">
    <header class="page-intro">
      <h1>{{ title }}</h1>
      <p>{{ description }}</p>
    </header>
    <section class="panel empty">
      <span class="empty-icon" aria-hidden="true"><slot name="icon" /></span>
      <h2>{{ emptyTitle }}</h2>
      <p class="quiet-text">{{ emptyDescription }}</p>
    </section>
  </div>
</template>

<style scoped>
.empty { min-height: 245px; display: grid; justify-items: center; align-content: center; text-align: center; gap: 10px; }
.empty-icon { height: 46px; width: 46px; display: grid; place-items: center; border-radius: 12px; background: #edf2ff; color: var(--accent); }
.empty-icon :slotted(svg) { width: 24px; height: 24px; }
</style>
