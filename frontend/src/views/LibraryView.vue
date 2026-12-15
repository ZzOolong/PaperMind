<script setup lang="ts">
import { Collection } from '@element-plus/icons-vue'
import ModuleScaffold from '../components/ModuleScaffold.vue'
</script>

<template>
  <ModuleScaffold title="文献库" description="集中管理论文题录与原始文件。"
    empty-title="文献导入尚未开放" empty-description="导入 PDF 或录入题录后，文献会显示在这里。">
    <template #icon><Collection /></template>
  </ModuleScaffold>
</template>
