<script setup>
import { computed } from 'vue'
import { categories, sentiments, priorities, label, tagType } from '../utils/constants'
const props = defineProps({ data: Object, loading: Boolean, canAnalyze: Boolean, stale: Boolean })
defineEmits(['analyze'])
const info = computed(() => props.data?.ai_analysis || props.data?.analysis || props.data || {})
const keywords = computed(() => {
  const value = info.value.keywords || []
  if (Array.isArray(value)) return value
  try { const parsed = JSON.parse(value); if (Array.isArray(parsed)) return parsed } catch { /* plain text */ }
  return String(value).split(/[,，、]/).filter(Boolean)
})
const source = computed(() => info.value.analysis_source || info.value.ai_source || info.value.source)
const analyzed = computed(() => Boolean(info.value.summary || info.value.category || info.value.sentiment))
</script>
<template>
  <el-card class="analysis-card" shadow="never" v-loading="loading">
    <template #header><div class="card-heading"><span>AI 智能分析</span><div class="inline-actions"><el-tag v-if="source" :type="['llm', 'ai', '大模型'].includes(source) ? 'primary' : 'warning'" size="small">{{ ['llm', 'ai', '大模型'].includes(source) ? '大模型' : '规则降级' }}</el-tag><el-button v-if="canAnalyze" type="primary" link :loading="loading" @click="$emit('analyze')">{{ analyzed ? '重新分析' : '开始分析' }}</el-button></div></div></template>
    <el-alert v-if="stale" title="录入内容已改变，请重新预分析以获取最新结果" type="warning" :closable="false" class="mb" />
    <template v-if="analyzed">
      <div class="analysis-tags"><el-tag>{{ label(categories, info.category) }}</el-tag><el-tag :type="tagType(info.sentiment)">{{ label(sentiments, info.sentiment) }}情感</el-tag><el-tag :type="tagType(info.priority)">{{ label(priorities, info.priority) }}优先级</el-tag></div>
      <h4>内容摘要</h4><p class="preserve">{{ info.summary || '暂无摘要' }}</p>
      <h4>关键词</h4><div class="analysis-tags"><el-tag v-for="word in keywords" :key="String(word)" type="info" effect="plain">{{ word }}</el-tag><span v-if="!keywords.length" class="muted">暂无关键词</span></div>
      <h4>建议回复</h4><div class="reply-box preserve">{{ info.suggested_reply || info.suggested_response || info.reply_suggestion || '暂无建议回复' }}</div>
    </template>
    <el-empty v-else description="完成分析后，将展示分类、情感和处理建议" :image-size="76" />
  </el-card>
</template>