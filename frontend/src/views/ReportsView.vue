<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { getReports, generateReport } from '../api/reports'
import { formatDate } from '../utils/constants'
const rows = ref([]), detail = ref(null), loading = ref(false), generating = ref(false), failed = ref(false)
const form = reactive({ title: '', days: 30 })
const content = computed(() => {
  const value = detail.value?.content ?? detail.value?.report_content
  if (typeof value !== 'string') return value || {}
  try { return JSON.parse(value) || {} } catch { return { summary: value } }
})
function list(value) {
  if (!value) return []
  if (Array.isArray(value)) return value
  if (typeof value !== 'string') return [value]
  try { const parsed = JSON.parse(value); if (Array.isArray(parsed)) return parsed } catch { /* plain text */ }
  return value.split('\n').filter(Boolean)
}
function itemText(item) {
  if (typeof item !== 'object' || !item) return item
  return [item.title || item.issue || item.name || item.category, item.description || item.suggestion || item.detail || item.content, item.count != null ? item.count + ' 次' : ''].filter(Boolean).join('：') || JSON.stringify(item)
}
const issues = computed(() => list(detail.value?.top_issues ?? detail.value?.high_frequency_issues ?? content.value.top_issues ?? content.value.high_frequency_issues ?? content.value.key_issues))
const suggestions = computed(() => list(detail.value?.recommendations ?? detail.value?.suggestions ?? content.value.recommendations ?? content.value.suggestions ?? content.value.improvement_suggestions))
async function load() {
  loading.value = true; failed.value = false
  try { const result = await getReports(); rows.value = Array.isArray(result) ? result : result.items || result.reports || []; if (!detail.value) detail.value = rows.value[0] || null }
  catch { failed.value = true } finally { loading.value = false }
}
async function generate() {
  if (!Number.isInteger(form.days) || form.days < 1 || form.days > 365) { ElMessage.warning('统计天数应在 1 至 365 天之间'); return }
  generating.value = true
  try {
    const report = await generateReport({ days: form.days, ...(form.title.trim() ? { title: form.title.trim() } : {}) })
    detail.value = report?.report || report || null
    ElMessage.success('报告生成成功')
    await load()
  } catch { /* handled */ } finally { generating.value = false }
}
onMounted(load)
</script>
<template>
  <div class="page-heading"><div><h1>归纳汇总报告</h1><p>汇总阶段反馈，提炼高频问题和服务改进建议。</p></div></div>
  <el-card shadow="never" class="mb"><template #header>生成新报告</template><el-form inline class="filter-form" @submit.prevent="generate"><el-form-item label="报告标题"><el-input v-model="form.title" maxlength="120" placeholder="选填，留空自动生成" /></el-form-item><el-form-item label="统计天数"><el-input-number v-model="form.days" :min="1" :max="365" :precision="0" /></el-form-item><el-form-item><el-button type="primary" native-type="submit" :loading="generating">生成 AI 报告</el-button></el-form-item></el-form></el-card>
  <div class="two-column report-grid"><el-card shadow="never"><template #header><div class="card-heading"><span>历史报告</span><el-button link type="primary" :loading="loading" @click="load">刷新</el-button></div></template><el-alert v-if="failed" title="历史报告加载失败" type="error" :closable="false" class="mb" /><el-table v-loading="loading" :data="rows" highlight-current-row @row-click="detail = $event"><el-table-column label="标题" min-width="145" show-overflow-tooltip><template #default="{ row }">{{ row.title || '工单汇总报告' }}</template></el-table-column><el-table-column label="生成时间" width="160"><template #default="{ row }">{{ formatDate(row.created_at) }}</template></el-table-column><el-table-column label="操作" width="70"><template #default="{ row }"><el-button link type="primary" @click.stop="detail = row">查看</el-button></template></el-table-column><template #empty><el-empty description="暂无历史报告" :image-size="65" /></template></el-table></el-card>
  <el-card shadow="never" v-loading="generating"><template #header>报告详情</template><template v-if="detail"><div class="card-heading"><h2>{{ detail.title || '工单汇总报告' }}</h2><el-tag v-if="detail.source" size="small" :type="detail.source === 'llm' ? 'success' : 'info'">{{ detail.source === 'llm' ? '大模型生成' : '规则汇总' }}</el-tag></div><p class="muted">{{ formatDate(detail.created_at) }} <span v-if="detail.date_range"> · 统计范围：{{ detail.date_range }}</span><span v-else-if="detail.days"> · 近 {{ detail.days }} 天</span><span v-if="detail.ticket_count != null"> · 工单数：{{ detail.ticket_count }}</span><span v-if="detail.operator_name"> · 生成人：{{ detail.operator_name }}</span></p><h4>核心摘要</h4><div class="reply-box preserve">{{ detail.summary || content.summary || content.core_summary || '暂无摘要' }}</div><h4>高频问题</h4><ol v-if="issues.length" class="report-list"><li v-for="(item, i) in issues" :key="i">{{ itemText(item) }}</li></ol><p v-else class="muted">暂无高频问题</p><h4>改进建议</h4><ol v-if="suggestions.length" class="report-list"><li v-for="(item, i) in suggestions" :key="i">{{ itemText(item) }}</li></ol><p v-else class="muted">暂无改进建议</p></template><el-empty v-else description="请选择或生成一份报告" :image-size="80" /></el-card></div>
</template>