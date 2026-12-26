import { createRouter, createWebHistory } from 'vue-router'
import { ensureUser } from '../stores/auth'
import { routeDestination } from '../utils/contracts'
const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', component: () => import('../views/LoginView.vue'), meta: { title: '账号登录', public: true } },
    { path: '/', component: () => import('../layouts/AppLayout.vue'), children: [
      { path: '', redirect: '/dashboard' },
      { path: 'dashboard', component: () => import('../views/DashboardView.vue'), meta: { title: '数据看板', roles: ['admin', 'handler'] } },
      { path: 'submit', component: () => import('../views/SubmitView.vue'), meta: { title: '投诉建议录入' } },
      { path: 'tickets', component: () => import('../views/TicketsView.vue'), meta: { title: '工单管理' } },
      { path: 'tickets/:id(\\d+)', component: () => import('../views/TicketDetailView.vue'), meta: { title: '工单详情' } },
      { path: 'reports', component: () => import('../views/ReportsView.vue'), meta: { title: '归纳汇总报告', roles: ['admin', 'handler'] } },
      { path: 'settings', component: () => import('../views/SettingsView.vue'), meta: { title: '大模型 API 设置', roles: ['admin'] } },
      { path: 'users', component: () => import('../views/UsersView.vue'), meta: { title: '用户管理', roles: ['admin'] } },
    ] },
    { path: '/:pathMatch(.*)*', component: () => import('../views/NotFoundView.vue'), meta: { title: '页面不存在' } },
  ],
})
router.beforeEach(async to => {
  document.title = `${to.meta.title || '首页'} · 投诉建议智能工单管理系统`
  let user
  try { user = await ensureUser() } catch { return to.meta.public ? true : { path: '/login', query: { redirect: to.fullPath } } }
  if (to.meta.public) return user ? routeDestination(user.role) : true
  if (!user) return { path: '/login', query: { redirect: to.fullPath } }
  if (to.meta.roles && !to.meta.roles.includes(user.role)) return routeDestination(user.role)
  return true
})
export default router