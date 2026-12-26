<script setup>
import { ref, reactive, computed, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { getTicket, analyzeTicket, transitionTicket } from '../api/tickets'
import { getUsers } from '../api/users'
import { auth, isAdmin } from '../stores/auth'
import { availableActions } from '../utils/contracts'
import { categories, statuses, sentiments, priorities, feedbackTypes, sources, actionLabels, label, tagType, formatDate } from '../utils/constants'
import AnalysisCard from '../components/AnalysisCard.vue'
const route = useRoute(), ticket = ref(null), loading = ref(false), failed = ref(false), analyzing = ref(false), handlers = ref([]), dialog = ref(false), saving = ref(false), action = ref(''), formRef = ref()
const form = reactive({ assignee_id: null, comment: '', resolution_note: '' })
const actions = computed(() => availableActions(ticket.value, auth.user))
const rules = computed(() => ({
  assignee_id: action.value === 'assign' ? [{ required: true, message: '请选择处理员', trigger: 'change' }] : [],
  resolution_note: action.value === 'resolve' ? [{ required: true, whitespace: true, message: '请填写处理结果', trigger: 'blur' }] : [],
  comment: ['reject', 'reopen'].includes(action.value) ? [{ required: true, whitespace: true, message: '请说明操作原因', trigger: 'blur' }] : [],
}))
let requestId = 0
async function load() {
  const id = ++requestId
  loading.value = true; failed.value = false; ticket.value = null
  try { const data = await getTicket(route.params.id); if (id === requestId) ticket.value = data }
  catch { if (id === requestId) failed.value = true }
  finally { if (id === requestId) loading.value = false }
}
async function analyze() {
  analyzing.value = true
  try { await analyzeTicket(route.params.id); ElMessage.success('分析完成'); await load() } catch { /* handled */ } finally { analyzing.value = false }
}
async function openAction(value) {
  action.value = value
  Object.assign(form, { assignee_id: ticket.value.assignee_id || null, comment: '', resolution_note: '' })
  if (value === 'assign') {
    try { const data = await getUsers({ role: 'handler' }); handlers.value = (Array.isArray(data) ? data : data.items || []).filter(user => user.is_active !== false && user.is_active !== 0) }
    catch { return }
  }
  dialog.value = true
}
async function transition() {
  if (!await formRef.value.validate().catch(() => false)) return
  saving.value = true
  const payload = { action: action.value, comment: form.comment }
  if (action.value === 'assign') payload.assignee_id = form.assignee_id
  if (action.value === 'resolve') payload.resolution_note = form.resolution_note
  try { await transitionTicket(ticket.value.id, payload); dialog.value = false; ElMessage.success('工单状态已更新'); await load() } catch { /* handled */ } finally { saving.value = false }
}
watch(() => route.params.id, load, { immediate: true })
</script>
<template>
  <div class="page-heading"><div><el-button link type="primary" @click="$router.push('/tickets')">← 返回工单列表</el-button><h1>工单详情 <small v-if="ticket" class="muted">#{{ ticket.id }}</small></h1></div><el-button :loading="loading" @click="load">刷新</el-button></div>
  <div v-loading="loading" class="detail-body">
    <el-result v-if="failed" icon="error" title="工单加载失败" sub-title="工单可能不存在，或您无权查看"><template #extra><el-button @click="load">重试</el-button></template></el-result>
    <div v-if="ticket" class="two-column detail-grid"><div>
      <el-card shadow="never" class="mb"><template #header><div class="card-heading"><strong>{{ ticket.title }}</strong><el-tag :type="tagType(ticket.status)">{{ label(statuses, ticket.status) }}</el-tag></div></template>
        <el-descriptions :column="2" border><el-descriptions-item label="反馈类型">{{ label(feedbackTypes, ticket.feedback_type) }}</el-descriptions-item><el-descriptions-item label="反馈来源">{{ label(sources, ticket.source) }}</el-descriptions-item><el-descriptions-item label="联系人">{{ ticket.reporter_name || '未填写' }}</el-descriptions-item><el-descriptions-item label="联系方式">{{ ticket.reporter_contact || '未填写' }}</el-descriptions-item><el-descriptions-item label="处理人">{{ ticket.assignee_name || ticket.assignee?.real_name || '未分派' }}</el-descriptions-item><el-descriptions-item label="创建时间">{{ formatDate(ticket.created_at) }}</el-descriptions-item><el-descriptions-item label="分类">{{ label(categories, ticket.category) }}</el-descriptions-item><el-descriptions-item label="优先级">{{ label(priorities, ticket.priority) }}</el-descriptions-item><el-descriptions-item label="情感">{{ label(sentiments, ticket.sentiment) }}</el-descriptions-item><el-descriptions-item label="更新时间">{{ formatDate(ticket.updated_at) }}</el-descriptions-item></el-descriptions>
        <h4>反馈内容</h4><p class="preserve ticket-content">{{ ticket.content }}</p><template v-if="ticket.resolution_note"><h4>处理结果</h4><div class="reply-box preserve">{{ ticket.resolution_note }}</div></template>
      </el-card>
      <el-card shadow="never" class="mb"><template #header>工单流转</template><div v-if="actions.length" class="inline-actions wrap"><el-button v-for="item in actions" :key="item" :type="item === 'reject' ? 'danger' : 'primary'" :plain="item !== 'resolve'" @click="openAction(item)">{{ actionLabels[item] }}</el-button></div><el-empty v-else :image-size="55" description="当前角色或状态暂无可执行的流转操作" /></el-card>
      <el-card shadow="never"><template #header>流转操作日志</template><el-timeline v-if="ticket.logs?.length"><el-timeline-item v-for="(log, index) in ticket.logs" :key="log.id || index" :timestamp="formatDate(log.created_at)" placement="top"><strong>{{ actionLabels[log.action] || ({ create: '创建工单', analyze: 'AI 分析', update: '更新信息' })[log.action] || log.action }}</strong><span class="muted log-user">{{ log.operator_name || log.user_name || log.operator?.real_name || '系统' }}</span><div v-if="log.from_status || log.to_status" class="muted mt-small">{{ label(statuses, log.from_status) }} → {{ label(statuses, log.to_status) }}</div><p v-if="log.comment || log.resolution_note" class="preserve">{{ log.comment || log.resolution_note }}</p></el-timeline-item></el-timeline><el-empty v-else description="暂无操作记录" :image-size="60" /></el-card>
    </div><AnalysisCard :data="ticket" :loading="analyzing" :can-analyze="isAdmin || auth.user?.role === 'handler'" @analyze="analyze" /></div>
  </div>
  <el-dialog v-model="dialog" :title="actionLabels[action] + '工单'" width="520px" destroy-on-close :close-on-click-modal="!saving" :show-close="!saving" :close-on-press-escape="!saving"><el-form ref="formRef" :model="form" :rules="rules" label-position="top" :disabled="saving" @submit.prevent="transition"><el-form-item v-if="action === 'assign'" label="分派处理员" prop="assignee_id"><el-select v-model="form.assignee_id" filterable placeholder="请选择处理员"><el-option v-for="user in handlers" :key="user.id" :value="user.id" :label="(user.real_name || user.username) + (user.department ? ' · ' + user.department : '')" /></el-select></el-form-item><el-form-item v-if="action === 'resolve'" label="处理结果" prop="resolution_note"><el-input v-model="form.resolution_note" type="textarea" :rows="4" maxlength="4000" show-word-limit /></el-form-item><el-form-item label="备注 / 操作原因" prop="comment"><el-input v-model="form.comment" type="textarea" :rows="3" maxlength="2000" /></el-form-item></el-form><template #footer><el-button :disabled="saving" @click="dialog = false">取消</el-button><el-button type="primary" :loading="saving" @click="transition">确认{{ actionLabels[action] }}</el-button></template></el-dialog>
</template>