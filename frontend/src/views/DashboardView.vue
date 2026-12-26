<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { getOverview } from '../api/analytics'
import { generateReport } from '../api/reports'
import { categories, sentiments, statuses, percent } from '../utils/constants'
import ChartPanel from '../components/ChartPanel.vue'
const router = useRouter(), days = ref(30), loading = ref(false), generating = ref(false), data = ref(null), failed = ref(false)
const kpi = computed(() => data.value?.kpi || {})
const cards = computed(() => [
  { title: '工单总量', value: kpi.value.total ?? '—', color: 'blue' },
  { title: '待处理工单', value: kpi.value.pending ?? '—', color: 'amber' },
  { title: '处理中', value: kpi.value.processing ?? '—', color: 'purple' },
  { title: '已解决', value: kpi.value.resolved ?? '—', color: 'green' },
  { title: '已关闭', value: kpi.value.closed ?? '—', color: 'slate' },
  { title: '平均解决时长', value: kpi.value.avg_resolve_hours == null ? '—' : Number(kpi.value.avg_resolve_hours).toFixed(1), unit: '小时', color: 'blue' },
  { title: '负面反馈占比', value: percent(kpi.value.negative_ratio), color: 'amber' },
  { title: 'AI 分析覆盖率', value: percent(kpi.value.ai_analyzed_ratio), color: 'green' },
])
const colors = ['#3675da', '#65a3ed', '#52b9a2', '#f0b857', '#9291d1', '#83b8bd', '#c4ccd8']
function entries(raw, mapping, field) {
  if (!raw) return []
  if (Array.isArray(raw)) return raw.map(item => ({ name: mapping[item[field] ?? item.name ?? item.label] || item[field] || item.name || item.label || '其他', value: Number(item.count ?? item.value ?? item.total ?? 0) }))
  return Object.entries(raw).map(([name, value]) => ({ name: mapping[name] || name, value: Number(value) }))
}
function pie(raw, mapping, field) {
  return { color: colors, tooltip: { trigger: 'item', renderMode: 'richText' }, legend: { bottom: 0, type: 'scroll' }, series: [{ type: 'pie', radius: ['42%', '66%'], center: ['50%', '44%'], data: entries(raw, mapping, field), label: { formatter: '{b}: {c}' } }] }
}
const categoryChart = computed(() => pie(data.value?.by_category, categories, 'category'))
const sentimentChart = computed(() => pie(data.value?.by_sentiment, sentiments, 'sentiment'))
const statusChart = computed(() => {
  const values = entries(data.value?.by_status, statuses, 'status')
  return { color: colors, tooltip: { trigger: 'axis', renderMode: 'richText' }, grid: { left: 40, right: 20, bottom: 45, top: 20, containLabel: true }, xAxis: { type: 'category', data: values.map(item => item.name), axisLabel: { interval: 0 } }, yAxis: { type: 'value', minInterval: 1 }, series: [{ type: 'bar', barMaxWidth: 34, data: values.map(item => item.value), itemStyle: { borderRadius: [4, 4, 0, 0] } }] }
})
const trendChart = computed(() => ({
  color: ['#3675da', '#e17676', '#52b9a2'], tooltip: { trigger: 'axis', renderMode: 'richText' }, legend: { bottom: 0 },
  grid: { left: 32, right: 20, top: 20, bottom: 50, containLabel: true },
  xAxis: { type: 'category', boundaryGap: false, data: (data.value?.trend || []).map(item => item.date) }, yAxis: { type: 'value', minInterval: 1 },
  series: [{ name: '新增工单', key: 'total' }, { name: '负面反馈', key: 'negative' }, { name: '已解决', key: 'resolved' }].map(item => ({ name: item.name, type: 'line', smooth: false, showSymbol: false, data: (data.value?.trend || []).map(row => row[item.key] || 0) })),
}))
let requestId = 0
async function load() {
  const id = ++requestId
  loading.value = true; failed.value = false
  try { const result = await getOverview(days.value); if (id === requestId) data.value = result } catch { if (id === requestId) { failed.value = true; data.value = null } } finally { if (id === requestId) loading.value = false }
}
async function generate() {
  generating.value = true
  try { await generateReport({ days: days.value }); ElMessage.success('汇总报告已生成'); router.push('/reports') } catch { /* handled */ } finally { generating.value = false }
}
onMounted(load)
</script>
<template>
  <div class="page-heading"><div><h1>数据看板</h1><p>掌握反馈动态与工单处理情况，为服务改进提供依据。</p></div><div class="inline-actions"><el-select v-model="days" style="width: 130px" @change="load"><el-option label="近 7 天" :value="7" /><el-option label="近 30 天" :value="30" /><el-option label="近 90 天" :value="90" /></el-select><el-button type="primary" :loading="generating" @click="generate">生成汇总报告</el-button></div></div>
  <el-alert v-if="failed" type="error" title="统计数据加载失败" :closable="false" class="mb"><template #default><el-button link @click="load">点击重试</el-button></template></el-alert>
  <div v-loading="loading"><div class="kpi-grid"><el-card v-for="card in cards" :key="card.title" shadow="never" class="kpi-card" :class="card.color"><div class="kpi-title">{{ card.title }}</div><div class="kpi-value">{{ data ? card.value : '—' }}<small>{{ card.unit }}</small></div><span class="kpi-mark"></span></el-card></div>
  <div class="chart-grid"><el-card shadow="never"><template #header>分类分布</template><ChartPanel v-if="data && kpi.total" :option="categoryChart" label="工单分类分布饼图" /><el-empty v-else description="暂无统计数据" /></el-card><el-card shadow="never"><template #header>情感分布</template><ChartPanel v-if="data && kpi.total" :option="sentimentChart" label="工单情感分布环图" /><el-empty v-else description="暂无统计数据" /></el-card><el-card shadow="never"><template #header>状态分布</template><ChartPanel v-if="data && kpi.total" :option="statusChart" label="工单状态分布柱状图" /><el-empty v-else description="暂无统计数据" /></el-card></div>
  <el-card shadow="never" class="mt"><template #header><div class="card-heading"><span>近 {{ days }} 天工单趋势</span><span class="muted caption">新增 · 负面 · 已解决</span></div></template><ChartPanel v-if="data?.trend?.length" :option="trendChart" label="工单数量变化趋势折线图" /><el-empty v-else description="暂无趋势数据" /></el-card></div>
</template>