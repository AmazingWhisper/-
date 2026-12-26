<script setup>
import { reactive, ref, watch } from 'vue'
import { useRouter, onBeforeRouteLeave } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { createTicket, previewAnalyze } from '../api/tickets'
import { feedbackTypes, sources } from '../utils/constants'
import AnalysisCard from '../components/AnalysisCard.vue'
const router = useRouter(), formRef = ref(), busy = ref(false), analyzing = ref(false), preview = ref(null), stale = ref(false), dirty = ref(false)
const form = reactive({ title: '', content: '', feedback_type: 'complaint', source: 'web', reporter_name: '', reporter_contact: '', auto_analyze: true })
const rules = { title: [{ required: true, whitespace: true, message: '请输入工单标题', trigger: 'blur' }], content: [{ required: true, whitespace: true, message: '请输入详细内容', trigger: 'blur' }] }
watch(form, () => { dirty.value = true }, { deep: true })
watch(() => [form.title, form.content], () => { if (preview.value) stale.value = true })
async function analyze() {
  if (!await formRef.value.validate().catch(() => false)) return
  analyzing.value = true
  const snapshot = { title: form.title, content: form.content }
  try {
    preview.value = await previewAnalyze(snapshot)
    stale.value = snapshot.title !== form.title || snapshot.content !== form.content
  } catch { /* handled */ } finally { analyzing.value = false }
}
async function submit() {
  if (!await formRef.value.validate().catch(() => false)) return
  busy.value = true
  try {
    const ticket = await createTicket({ ...form })
    dirty.value = false
    ElMessage.success('工单提交成功')
    router.push(ticket?.id ? `/tickets/${ticket.id}` : '/tickets')
  } catch { /* handled */ } finally { busy.value = false }
}
onBeforeRouteLeave(async () => {
  if (!dirty.value) return true
  try { await ElMessageBox.confirm('尚有未提交的录入内容，确定离开吗？', '离开确认', { type: 'warning' }); return true } catch { return false }
})
</script>
<template>
  <div class="page-heading"><div><h1>投诉建议录入</h1><p>记录反馈内容，借助 AI 快速识别诉求与处理优先级。</p></div></div>
  <div class="two-column submit-grid"><el-card shadow="never"><template #header>反馈信息</template><el-form ref="formRef" :model="form" :rules="rules" label-position="top" :disabled="busy" @submit.prevent="submit">
    <el-form-item label="标题" prop="title"><el-input v-model="form.title" maxlength="200" show-word-limit placeholder="请简要概括需要反馈的问题" /></el-form-item>
    <el-form-item label="详细内容" prop="content"><el-input v-model="form.content" type="textarea" :rows="9" maxlength="10000" show-word-limit placeholder="请描述发生时间、地点、具体情况及您的诉求，便于工作人员处理。" /></el-form-item>
    <div class="form-grid"><el-form-item label="反馈类型"><el-select v-model="form.feedback_type"><el-option v-for="(text, key) in feedbackTypes" :key="key" :label="text" :value="key" /></el-select></el-form-item><el-form-item label="反馈来源"><el-select v-model="form.source"><el-option v-for="(text, key) in sources" :key="key" :label="text" :value="key" /></el-select></el-form-item><el-form-item label="联系人"><el-input v-model="form.reporter_name" maxlength="50" placeholder="选填，联系人姓名" /></el-form-item><el-form-item label="联系方式"><el-input v-model="form.reporter_contact" maxlength="120" placeholder="选填，电话或邮箱" /></el-form-item></div>
    <el-form-item><el-checkbox v-model="form.auto_analyze">提交后自动进行 AI 智能分析</el-checkbox></el-form-item>
    <div class="inline-actions"><el-button type="primary" native-type="submit" :loading="busy">提交工单</el-button><el-button :loading="analyzing" @click="analyze">AI 智能预分析</el-button></div>
  </el-form></el-card><div><AnalysisCard :data="preview" :loading="analyzing" :stale="stale" /><el-alert class="mt" title="预分析结果仅供参考" description="提交前请核对反馈信息。AI 分析用于辅助工作人员判断，最终处理以实际核实结果为准。" type="info" :closable="false" show-icon /></div></div>
</template>