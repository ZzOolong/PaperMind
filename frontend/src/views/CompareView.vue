<script setup lang="ts">
import { Files } from '@element-plus/icons-vue'
import ModuleScaffold from '../components/ModuleScaffold.vue'
</script>

<template>
  <ModuleScaffold title="文献对比" description="在同一视图下比较多篇论文。"
    empty-title="当前没有对比条目" empty-description="文献入库后，可选择论文并列查看研究方法与结论。">
    <template #icon><Files /></template>
  </ModuleScaffold>
</template>
