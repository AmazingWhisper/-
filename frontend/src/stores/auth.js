import { reactive, computed } from 'vue'
import { getMe } from '../api/auth'
import { TOKEN_KEY, resetSessionRedirect } from '../api/http'
export const auth = reactive({ user: null })
let pending
export const isAdmin = computed(() => auth.user?.role === 'admin')
export function setSession(data) {
  if (!data?.token || !data?.user) throw new Error('登录响应缺少用户或令牌')
  localStorage.setItem(TOKEN_KEY, data.token)
  auth.user = data.user
  resetSessionRedirect()
}
export function clearSession() {
  localStorage.removeItem(TOKEN_KEY)
  auth.user = null
}
export async function ensureUser() {
  if (!localStorage.getItem(TOKEN_KEY)) return null
  if (auth.user) return auth.user
  if (!pending) pending = getMe().then(user => { auth.user = user; return user }).finally(() => { pending = null })
  return pending
}