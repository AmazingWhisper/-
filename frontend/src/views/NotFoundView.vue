<script setup>
import { useRouter } from 'vue-router'
import { auth } from '../stores/auth'
import { routeDestination } from '../utils/contracts'
const router = useRouter()
</script>
<template><el-result icon="warning" title="页面不存在" sub-title="请检查访问地址，或返回系统首页"><template #extra><el-button type="primary" @click="router.push(routeDestination(auth.user?.role))">返回首页</el-button></template></el-result></template>