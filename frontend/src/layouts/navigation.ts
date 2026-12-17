import { Collection, DataAnalysis, Files, Grid, Reading, Setting, ChatDotRound, Notebook } from '@element-plus/icons-vue'

export const researchNavigation = [
  { name: 'library', label: '文献库', icon: Collection, description: '管理文献与题录。' },
  { name: 'reader', label: '阅读器', icon: Reading, description: '集中阅读论文与原文。' },
  { name: 'analysis', label: '分析', icon: DataAnalysis, description: '查看文献集合的分析结果。' },
  { name: 'assistant', label: '研究助手', icon: ChatDotRound, description: '围绕文献开展问答。' },
  { name: 'compare', label: '文献对比', icon: Files, description: '比较多篇论文的方法与结论。' },
  { name: 'notes', label: '阅读笔记', icon: Notebook, description: '整理和导出阅读记录。' },
] as const

export const workspaceNavigation = [
  { name: 'dashboard', label: '工作台', icon: Grid },
  ...researchNavigation,
  { name: 'settings', label: '设置', icon: Setting },
] as const
