import axios from 'axios'
import { ElMessage } from 'element-plus'

export const TOKEN_KEY = 'smart-ticket-token'
const http = axios.create({ baseURL: '/api', timeout: 90000 })
http.interceptors.request.use(config => {
  const token = localStorage.getItem(TOKEN_KEY)
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})
let redirecting = false
http.interceptors.response.use(response => {
  if (response.config.responseType === 'blob') return response
  const body = response.data
  if (body?.code !== 0) {
    const error = new Error(body?.message || '服务器响应格式不正确')
    ElMessage.error(error.message)
    return Promise.reject(error)
  }
  return body.data
}, async error => {
  let message = error.response?.data?.message
  if (error.response?.data instanceof Blob) {
    try { message = JSON.parse(await error.response.data.text()).message } catch { /* fallback */ }
  }
  if (error.response?.status === 401 && !error.config?.url?.startsWith('/auth/login') && !error.config?.url?.startsWith('/auth/register')) {
    localStorage.removeItem(TOKEN_KEY)
    if (!redirecting) {
      redirecting = true
      window.dispatchEvent(new Event('session-expired'))
    }
    message = '登录已过期，请重新登录'
  }
  ElMessage.error(message || (error.code === 'ECONNABORTED' ? '请求超时，请稍后重试' : '请求失败，请检查网络和后端服务'))
  return Promise.reject(error)
})
export function resetSessionRedirect() { redirecting = false }
export default http