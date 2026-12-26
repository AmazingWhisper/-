<script setup>
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { DataAnalysis, EditPen, Tickets, Document, Setting, User, SwitchButton, Fold, Expand } from '@element-plus/icons-vue'
import { auth, clearSession } from '../stores/auth'
import { roles, label } from '../utils/constants'
const route = useRoute(), router = useRouter(), collapsed = ref(false)
const menus = computed(() => [
  { path: '/dashboard', title: '数据看板', icon: DataAnalysis, roles: ['admin', 'handler'] },
  { path: '/submit', title: '投诉建议录入', icon: EditPen },
  { path: '/tickets', title: '工单管理', icon: Tickets },
  { path: '/reports', title: '归纳汇总报告', icon: Document, roles: ['admin', 'handler'] },
  { path: '/settings', title: '大模型 API 设置', icon: Setting, roles: ['admin'] },
  { path: '/users', title: '用户管理', icon: User, roles: ['admin'] },
].filter(item => !item.roles || item.roles.includes(auth.user?.role)))
const activeMenu = computed(() => route.path.startsWith('/tickets/') ? '/tickets' : route.path)
function logout() { clearSession(); router.replace('/login') }
</script>
<template>
  <div class="app-shell" :class="{ 'is-collapsed': collapsed }">
    <aside class="sidebar">
      <div class="brand"><div class="brand-symbol">智</div><div v-if="!collapsed"><strong>智能工单管理</strong><small>投诉建议服务平台</small></div></div>
      <div v-if="!collapsed" class="nav-caption">工作空间</div>
      <el-menu :default-active="activeMenu" :collapse="collapsed" router background-color="transparent" text-color="#c1cee0" active-text-color="#fff">
        <el-menu-item v-for="menu in menus" :key="menu.path" :index="menu.path"><el-icon><component :is="menu.icon" /></el-icon><template #title>{{ menu.title }}</template></el-menu-item>
      </el-menu>
      <div v-if="!collapsed" class="sidebar-footer"><span class="status-dot"></span> 基于大模型 API 的智能服务</div>
    </aside>
    <div class="main-shell">
      <header class="topbar"><div class="topbar-left"><el-button text :icon="collapsed ? Expand : Fold" aria-label="展开或收起导航" @click="collapsed = !collapsed" /><el-breadcrumb separator="/"><el-breadcrumb-item>工作台</el-breadcrumb-item><el-breadcrumb-item>{{ route.meta.title }}</el-breadcrumb-item></el-breadcrumb></div><div class="user-menu"><el-tag type="info" effect="plain">{{ label(roles, auth.user?.role) }}</el-tag><el-dropdown><span class="user-name"><el-avatar :size="30">{{ (auth.user?.real_name || auth.user?.username || '用').slice(0, 1) }}</el-avatar>{{ auth.user?.real_name || auth.user?.username }}</span><template #dropdown><el-dropdown-menu><el-dropdown-item disabled>{{ auth.user?.department || '未设置部门' }}</el-dropdown-item><el-dropdown-item @click="logout">退出登录</el-dropdown-item></el-dropdown-menu></template></el-dropdown><el-button text :icon="SwitchButton" @click="logout">退出</el-button></div></header>
      <main class="page-content"><router-view /></main>
      <footer class="page-footer">基于大模型 API 的投诉建议智能工单管理系统</footer>
    </div>
  </div>
</template>