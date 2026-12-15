<script setup lang="ts">
import { ChatDotRound } from '@element-plus/icons-vue'
import ModuleScaffold from '../components/ModuleScaffold.vue'
</script>

<template>
  <ModuleScaffold title="研究助手" description="围绕选定文献提问并回查原文。"
    empty-title="文献问答尚未开放" empty-description="文献检索与模型服务接入后，可在此查看答案及引用。">
    <template #icon><ChatDotRound /></template>
  </ModuleScaffold>
</template>
