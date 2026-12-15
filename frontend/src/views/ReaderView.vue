<script setup lang="ts">
import { Reading } from '@element-plus/icons-vue'
import ModuleScaffold from '../components/ModuleScaffold.vue'
</script>

<template>
  <ModuleScaffold title="阅读器" description="在阅读区查看论文正文及页码。"
    empty-title="当前没有打开的文献" empty-description="文献入库后，可从文献库选择论文进入阅读器。">
    <template #icon><Reading /></template>
  </ModuleScaffold>
</template>
