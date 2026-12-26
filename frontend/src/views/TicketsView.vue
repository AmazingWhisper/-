<script setup>
import { reactive, ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getTickets, deleteTicket, batchAnalyze, exportTickets } from '../api/tickets'
import { categories, sentiments, statuses, priorities, feedbackTypes, label, tagType, formatDate } from '../utils/constants'
import { isAdmin, auth } from '../stores/auth'
const filters = reactive({ keyword: '', category: '', sentiment: '', status: '', priority: '', feedback_type: '', assignee_id: '' })
const rows = ref([]), total = ref(0), page = ref(1), pageSize = ref(10), loading = ref(false), selected = ref([]), batchBusy = ref(false), exportBusy = ref(false), failed = ref(false), table = ref()
let requestId = 0
const filterFields = [{ key: 'category', title: '分类', options: categories }, { key: 'sentiment', title: '情感', options: sentiments }, { key: 'status', title: '状态', options: statuses }, { key: 'priority', title: '优先级', options: priorities }, { key: 'feedback_type', title: '反馈类型', options: feedbackTypes }]
function params() { return Object.fromEntries(Object.entries(filters).filter(([, value]) => value !== '')) }
async function load() {
  const id = ++requestId
  loading.value = true
  failed.value = false
  selected.value = []
  table.value?.clearSelection()
  try { const data = await getTickets({ ...params(), page: page.value, page_size: pageSize.value }); if (id === requestId) { rows.value = data.items || []; total.value = data.total || 0 } }
  catch { if (id === requestId) { failed.value = true; rows.value = []; total.value = 0 } }
  finally { if (id === requestId) loading.value = false }
}
function search() { page.value = 1; load() }
function reset() { Object.keys(filters).forEach(key => { filters[key] = '' }); search() }
async function remove(row) {
  try { await ElMessageBox.confirm(`确定删除工单“${row.title}”？此操作无法撤销。`, '删除工单', { type: 'warning' }) } catch { return }
  try { await deleteTicket(row.id); ElMessage.success('删除成功'); if (rows.value.length === 1 && page.value > 1) page.value--; await load() } catch { /* handled */ }
}
async function batch() {
  batchBusy.value = true
  try { await batchAnalyze(selected.value.map(row => row.id)); ElMessage.success('批量分析完成'); await load() } catch { /* handled */ } finally { batchBusy.value = false }
}
async function download() {
  exportBusy.value = true
  try { await exportTickets(params()); ElMessage.success('CSV 导出成功') } catch { /* handled */ } finally { exportBusy.value = false }
}
onMounted(load)
</script>
<template>
  <div class="page-heading"><div><h1>工单管理</h1><p>集中检索和跟踪投诉建议，推动诉求有序流转。</p></div><el-button type="primary" @click="$router.push('/submit')">新建工单</el-button></div>
  <el-card shadow="never" class="mb"><el-form inline class="filter-form" @submit.prevent="search"><el-form-item label="关键词"><el-input v-model="filters.keyword" clearable placeholder="搜索标题或内容" @clear="search" /></el-form-item><el-form-item v-for="field in filterFields" :key="field.key" :label="field.title"><el-select v-model="filters[field.key]" clearable placeholder="全部"><el-option v-for="(text, key) in field.options" :key="key" :label="text" :value="key" /></el-select></el-form-item><el-form-item><el-button type="primary" native-type="submit">查询</el-button><el-button @click="reset">重置</el-button></el-form-item></el-form></el-card>
  <el-card shadow="never"><template #header><div class="card-heading"><span>工单列表 <small class="muted">共 {{ total }} 条</small></span><div class="inline-actions"><el-button v-if="auth.user?.role !== 'user'" :disabled="!selected.length || loading" :loading="batchBusy" @click="batch">批量 AI 分析{{ selected.length ? '（' + selected.length + '）' : '' }}</el-button><el-button :loading="exportBusy" @click="download">导出 CSV</el-button></div></div></template>
    <el-alert v-if="failed" title="工单加载失败，请检查后端连接后重试" type="error" :closable="false" class="mb"><template #default><el-button link type="primary" @click="load">重新加载</el-button></template></el-alert>
    <el-table ref="table" v-loading="loading" :data="rows" row-key="id" stripe @selection-change="selected = $event"><el-table-column v-if="auth.user?.role !== 'user'" type="selection" width="44" /><el-table-column prop="id" label="编号" width="76" /><el-table-column label="标题" min-width="200" show-overflow-tooltip><template #default="{ row }"><el-link type="primary" :underline="false" @click="$router.push('/tickets/' + row.id)">{{ row.title }}</el-link></template></el-table-column><el-table-column label="分类" width="108"><template #default="{ row }">{{ label(categories, row.category) }}</template></el-table-column><el-table-column label="情感" width="85"><template #default="{ row }"><el-tag :type="tagType(row.sentiment)" size="small">{{ label(sentiments, row.sentiment) }}</el-tag></template></el-table-column><el-table-column label="状态" width="95"><template #default="{ row }"><el-tag :type="tagType(row.status)" size="small">{{ label(statuses, row.status) }}</el-tag></template></el-table-column><el-table-column label="优先级" width="80"><template #default="{ row }"><el-tag :type="tagType(row.priority)" size="small" effect="plain">{{ label(priorities, row.priority) }}</el-tag></template></el-table-column><el-table-column label="类型" width="75"><template #default="{ row }">{{ label(feedbackTypes, row.feedback_type) }}</template></el-table-column><el-table-column label="处理人" width="100"><template #default="{ row }">{{ row.assignee_name || row.assignee?.real_name || '未分派' }}</template></el-table-column><el-table-column label="创建时间" width="170"><template #default="{ row }">{{ formatDate(row.created_at) }}</template></el-table-column><el-table-column label="操作" :width="isAdmin ? 120 : 70" fixed="right"><template #default="{ row }"><el-button link type="primary" @click="$router.push('/tickets/' + row.id)">查看</el-button><el-button v-if="isAdmin" link type="danger" @click="remove(row)">删除</el-button></template></el-table-column><template #empty><el-empty description="暂无符合条件的工单" :image-size="70" /></template></el-table>
    <div class="pagination"><el-pagination v-model:current-page="page" v-model:page-size="pageSize" :page-sizes="[10, 20, 50]" :total="total" layout="total, sizes, prev, pager, next" @current-change="load" @size-change="search" /></div>
  </el-card>
</template>