import { createApp } from 'vue'
import ElementPlus from 'element-plus'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import 'element-plus/dist/index.css'
import './styles/main.css'
import App from './App.vue'
import router from './router'
import { clearSession } from './stores/auth'
window.addEventListener('session-expired', () => {
  const redirect = router.currentRoute.value.fullPath
  clearSession()
  router.replace({ path: '/login', query: { redirect } })
})
createApp(App).use(router).use(ElementPlus, { locale: zhCn }).mount('#app')