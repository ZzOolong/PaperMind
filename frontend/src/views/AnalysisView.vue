<script setup lang="ts">
import { DataAnalysis } from '@element-plus/icons-vue'
import ModuleScaffold from '../components/ModuleScaffold.vue'
</script>

<template>
  <ModuleScaffold title="分析" description="查看选定文献集合的统计结果。"
    empty-title="暂无分析结果" empty-description="文献分析接入后，此处将展示基于文献数据生成的结果。">
    <template #icon><DataAnalysis /></template>
  </ModuleScaffold>
</template>
