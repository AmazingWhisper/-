<script setup>
import { reactive, ref } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { login, register } from '../api/auth'
import { setSession } from '../stores/auth'
import { routeDestination } from '../utils/contracts'
const router = useRouter(), route = useRoute(), mode = ref('login'), busy = ref(false), formRef = ref()
const form = reactive({ username: '', password: '', real_name: '', email: '' })
const rules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }, { min: 3, max: 40, message: '用户名应为 3–40 个字符', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }, { min: 6, max: 128, message: '密码应为 6–128 个字符', trigger: 'blur' }],
  real_name: [{ required: true, whitespace: true, message: '请输入真实姓名', trigger: 'blur' }],
  email: [{ type: 'email', message: '请输入正确的邮箱地址', trigger: 'blur' }],
}
function switchMode() { formRef.value?.clearValidate(); form.password = '' }
async function submit() {
  if (!await formRef.value.validate().catch(() => false)) return
  busy.value = true
  try {
    const data = await (mode.value === 'login' ? login({ username: form.username.trim(), password: form.password }) : register({ ...form, username: form.username.trim() }))
    setSession(data)
    ElMessage.success(mode.value === 'login' ? '登录成功' : '注册成功')
    router.replace(routeDestination(data.user.role, route.query.redirect))
  } catch { /* handled by HTTP interceptor */ } finally { busy.value = false }
}
</script>
<template>
  <div class="login-page"><section class="login-intro"><div class="login-brand"><span class="brand-symbol">智</span> 智能工单管理系统</div><div class="intro-body"><span class="intro-eyebrow">校园服务 · 智能协同</span><h1>让每一份反馈<br />得到认真回应</h1><p>以大模型理解诉求，以规范流程推动处理。<br />实现投诉建议的智能分类、协同流转与持续改进。</p><div class="intro-features"><span>智能识别诉求</span><span>全流程可追溯</span><span>数据辅助决策</span></div></div><small>基于大模型 API 的投诉建议智能工单管理系统</small></section>
  <section class="login-panel"><div class="login-card"><h2>{{ mode === 'login' ? '欢迎登录' : '创建账号' }}</h2><p class="muted">登录后即可使用投诉建议与工单服务</p><el-tabs v-model="mode" stretch @tab-change="switchMode"><el-tab-pane name="login" label="账号登录" /><el-tab-pane name="register" label="用户注册" /></el-tabs>
    <el-form ref="formRef" :model="form" :rules="rules" label-position="top" size="large" @submit.prevent="submit">
      <el-form-item label="用户名" prop="username"><el-input v-model="form.username" placeholder="请输入用户名" autocomplete="username" maxlength="40" /></el-form-item>
      <el-form-item v-if="mode === 'register'" label="真实姓名" prop="real_name"><el-input v-model="form.real_name" placeholder="请输入真实姓名" maxlength="40" /></el-form-item>
      <el-form-item v-if="mode === 'register'" label="电子邮箱（可选）" prop="email"><el-input v-model="form.email" placeholder="用于联系反馈" maxlength="120" /></el-form-item>
      <el-form-item label="密码" prop="password"><el-input v-model="form.password" type="password" show-password :autocomplete="mode === 'login' ? 'current-password' : 'new-password'" placeholder="请输入至少 6 位密码" maxlength="128" /></el-form-item>
      <el-button type="primary" native-type="submit" class="full-width" :loading="busy">{{ mode === 'login' ? '登 录' : '注 册' }}</el-button>
    </el-form>
    <div class="demo-accounts"><strong>演示账号</strong><p>管理员：admin / admin123</p><p>处理员：handler1 / handler123</p><p>普通用户：user1 / user123</p></div>
  </div></section></div>
</template>