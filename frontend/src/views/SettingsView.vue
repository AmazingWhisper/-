<script setup>
import { reactive, ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { getLlmSettings, saveLlmSettings, testLlmSettings } from '../api/settings'
const form = reactive({ enabled: false, base_url: '', model: '', api_key: '', timeout: 30 })
const info = ref({}), formRef = ref(), loading = ref(false), saving = ref(false), testing = ref(false), loaded = ref(false), result = ref(null), dirty = ref(false)
const templates = [
  { title: 'DeepSeek', url: 'https://api.deepseek.com/v1', model: 'deepseek-chat' },
  { title: '通义千问', url: 'https://dashscope.aliyuncs.com/compatible-mode/v1', model: 'qwen-plus' },
  { title: '智谱', url: 'https://open.bigmodel.cn/api/paas/v4', model: 'glm-4-flash' },
  { title: 'OpenAI', url: 'https://api.openai.com/v1', model: '' },
]
const rules = {
  base_url: [{ validator: (_, value, callback) => {
    if (!value && !form.enabled) return callback()
    try { if (/^https?:$/.test(new URL(value).protocol)) return callback() } catch { /* show validation message */ }
    callback(new Error('请输入完整的 HTTP 或 HTTPS 地址'))
  }, trigger: 'blur' }],
  model: [{ validator: (_, value, callback) => form.enabled && !value?.trim() ? callback(new Error('请输入模型名称')) : callback(), trigger: 'blur' }],
  timeout: [{ required: true, type: 'number', min: 1, max: 180, message: '请输入 1–180 秒', trigger: 'change' }],
}
function apply(data) {
  info.value = data
  Object.assign(form, { enabled: !!data.enabled, base_url: data.base_url || '', model: data.model || '', api_key: '', timeout: data.timeout ?? 30 })
  dirty.value = false
}
function choose(template) { form.base_url = template.url; form.model = template.model; dirty.value = true; result.value = null }
async function load() {
  loading.value = true
  try { apply(await getLlmSettings()); loaded.value = true } catch { /* handled */ } finally { loading.value = false }
}
async function save() {
  if (!await formRef.value.validate().catch(() => false)) return
  saving.value = true
  try {
    const { api_key, ...payload } = form
    const saved = await saveLlmSettings({ ...payload, base_url: payload.base_url.trim(), model: payload.model.trim(), ...(api_key.trim() ? { api_key: api_key.trim() } : {}) })
    form.api_key = ''
    if (typeof saved?.enabled === 'boolean' && 'has_api_key' in saved) apply(saved)
    else { loaded.value = false; await load() }
    result.value = null
    ElMessage.success('大模型设置已保存')
  } catch { /* handled */ } finally { saving.value = false }
}
async function testConnection() {
  testing.value = true; result.value = null
  try { result.value = await testLlmSettings() } catch { /* handled */ } finally { testing.value = false }
}
onMounted(load)
</script>
<template>
  <div class="page-heading"><div><h1>大模型 API 设置</h1><p>配置用于工单分析与报告生成的模型接口。</p></div></div>
  <el-card shadow="never" class="settings-card" v-loading="loading"><template #header>模型连接配置</template>
    <el-alert v-if="!loaded && !loading" title="配置加载失败" type="error" :closable="false" class="mb"><template #default><el-button link @click="load">重新加载</el-button></template></el-alert>
    <el-form ref="formRef" :model="form" :rules="rules" label-position="top" :disabled="saving || testing || !loaded" @submit.prevent="save" @change="dirty = true">
      <el-form-item label="启用大模型"><el-switch v-model="form.enabled" @change="dirty = true" /><span class="muted log-user">停用时由后端规则辅助分析</span></el-form-item>
      <el-form-item label="Base URL 快捷模板"><div class="inline-actions wrap"><el-button v-for="template in templates" :key="template.title" plain @click="choose(template)">{{ template.title }}</el-button></div></el-form-item>
      <el-form-item label="Base URL" prop="base_url"><el-input v-model="form.base_url" placeholder="https://example.com/v1" @input="dirty = true" /></el-form-item>
      <el-form-item label="Model" prop="model"><el-input v-model="form.model" placeholder="请输入服务商提供的模型标识" @input="dirty = true" /></el-form-item>
      <el-form-item label="API Key"><el-input v-model="form.api_key" type="password" show-password autocomplete="new-password" :placeholder="info.has_api_key ? '已配置，留空保留现有密钥' : '请输入 API Key'" @input="dirty = true" /><span v-if="info.api_key_masked" class="muted caption">当前密钥：{{ info.api_key_masked }}</span></el-form-item>
      <el-form-item label="超时时间（秒）" prop="timeout"><el-input-number v-model="form.timeout" :min="1" :max="180" :precision="0" @change="dirty = true" /></el-form-item>
      <div class="inline-actions"><el-button type="primary" native-type="submit" :loading="saving">保存设置</el-button><el-button :loading="testing" :disabled="dirty || !form.enabled" @click="testConnection">测试连接</el-button></div><p class="muted caption">连接测试使用服务端已保存的配置；修改后请先保存。</p>
    </el-form>
    <el-alert v-if="result" class="mt" :title="result.ok ? '连接成功' : '连接失败'" :type="result.ok ? 'success' : 'error'" :closable="false" show-icon><template #default><p>{{ result.message }}</p><p v-if="result.model || result.latency_ms != null">{{ result.model }} <span v-if="result.latency_ms != null"> · {{ result.latency_ms }} ms</span></p><p v-if="result.sample" class="preserve">{{ result.sample }}</p></template></el-alert>
  </el-card>
</template>