<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { getUsers, createUser, updateUser } from '../api/users'
import { auth } from '../stores/auth'
import { roles, label, formatDate } from '../utils/constants'
const users = ref([]), loading = ref(false), failed = ref(false), dialog = ref(false), editing = ref(null), saving = ref(false), formRef = ref()
const self = computed(() => editing.value != null && String(editing.value) === String(auth.user?.id))
const form = reactive({ username: '', password: '', real_name: '', email: '', role: 'user', department: '', is_active: true })
const active = user => user.is_active !== false && user.is_active !== 0
const rules = {
  username: [{ required: true, whitespace: true, message: '请输入用户名', trigger: 'blur' }, { min: 3, max: 40, message: '长度须为 3–40 个字符', trigger: 'blur' }],
  password: [{ required: true, min: 6, max: 128, message: '请输入 6–128 位密码', trigger: 'blur' }],
  real_name: [{ required: true, whitespace: true, message: '请输入真实姓名', trigger: 'blur' }],
  email: [{ type: 'email', message: '邮箱格式不正确', trigger: 'blur' }],
}
async function load() {
  loading.value = true; failed.value = false
  try { const data = await getUsers(); users.value = Array.isArray(data) ? data : data.items || data.users || [] }
  catch { failed.value = true } finally { loading.value = false }
}
function open(user) {
  editing.value = user?.id ?? null
  Object.assign(form, { username: user?.username || '', password: '', real_name: user?.real_name || '', email: user?.email || '', role: user?.role || 'user', department: user?.department || '', is_active: user ? active(user) : true })
  dialog.value = true
}
async function save() {
  if (!await formRef.value.validate().catch(() => false)) return
  saving.value = true
  try {
    if (editing.value != null) {
      const editable = { real_name: form.real_name.trim(), email: form.email.trim(), department: form.department.trim() }
      await updateUser(editing.value, self.value ? editable : { ...editable, role: form.role, is_active: form.is_active })
      if (self.value) Object.assign(auth.user, editable)
    } else await createUser({ ...form, username: form.username.trim(), real_name: form.real_name.trim(), email: form.email.trim(), department: form.department.trim() })
    dialog.value = false
    ElMessage.success('用户信息已保存')
    await load()
  } catch { /* handled */ } finally { saving.value = false }
}
onMounted(load)
</script>
<template>
  <div class="page-heading"><div><h1>用户管理</h1><p>维护账号信息、角色和部门，管理系统访问权限。</p></div><el-button type="primary" @click="open()">新增用户</el-button></div>
  <el-card shadow="never"><template #header><div class="card-heading"><span>用户列表 <small class="muted">共 {{ users.length }} 人</small></span><el-button link type="primary" :loading="loading" @click="load">刷新</el-button></div></template>
    <el-alert v-if="failed" title="用户列表加载失败" type="error" :closable="false" class="mb" />
    <el-table v-loading="loading" :data="users" stripe><el-table-column prop="username" label="用户名" min-width="120" /><el-table-column prop="real_name" label="姓名" min-width="100" /><el-table-column label="角色" width="110"><template #default="{ row }"><el-tag :type="row.role === 'admin' ? 'primary' : 'info'">{{ label(roles, row.role) }}</el-tag></template></el-table-column><el-table-column prop="department" label="部门" min-width="120" /><el-table-column prop="email" label="邮箱" min-width="160" show-overflow-tooltip /><el-table-column label="状态" width="90"><template #default="{ row }"><el-tag :type="active(row) ? 'success' : 'info'">{{ active(row) ? '已启用' : '已停用' }}</el-tag></template></el-table-column><el-table-column label="创建时间" width="170"><template #default="{ row }">{{ formatDate(row.created_at) }}</template></el-table-column><el-table-column label="操作" width="80" fixed="right"><template #default="{ row }"><el-button link type="primary" @click="open(row)">编辑</el-button></template></el-table-column><template #empty><el-empty description="暂无用户" :image-size="65" /></template></el-table>
  </el-card>
  <el-dialog v-model="dialog" :title="editing != null ? '编辑用户' : '新增用户'" width="560px" destroy-on-close :close-on-click-modal="!saving" :show-close="!saving" :close-on-press-escape="!saving"><el-form ref="formRef" :model="form" :rules="rules" label-position="top" :disabled="saving" @submit.prevent="save"><div class="form-grid"><el-form-item label="用户名" prop="username"><el-input v-model="form.username" maxlength="40" :disabled="editing != null" /></el-form-item><el-form-item v-if="editing == null" label="初始密码" prop="password"><el-input v-model="form.password" type="password" show-password autocomplete="new-password" maxlength="128" /></el-form-item><el-form-item label="真实姓名" prop="real_name"><el-input v-model="form.real_name" maxlength="40" /></el-form-item><el-form-item label="电子邮箱" prop="email"><el-input v-model="form.email" maxlength="120" /></el-form-item><el-form-item label="部门"><el-input v-model="form.department" maxlength="80" /></el-form-item><el-form-item label="角色"><el-select v-model="form.role" :disabled="self"><el-option v-for="(text, key) in roles" :key="key" :label="text" :value="key" /></el-select></el-form-item></div><el-form-item label="启用账号"><el-switch v-model="form.is_active" :disabled="self" /></el-form-item></el-form><template #footer><el-button :disabled="saving" @click="dialog = false">取消</el-button><el-button type="primary" :loading="saving" @click="save">保存</el-button></template></el-dialog>
</template>