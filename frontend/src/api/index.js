import axios from 'axios'
import { reactive } from 'vue'

export const session = reactive({
  loggedIn: !!localStorage.getItem('token'),
  username: localStorage.getItem('username') || '',
})
const api = axios.create({ baseURL: '/api', timeout: 30000 })
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})
export function clearSession() {
  localStorage.removeItem('token')
  localStorage.removeItem('username')
  session.loggedIn = false
  session.username = ''
}
export function saveToken(token, username) {
  localStorage.setItem('token', token)
  localStorage.setItem('username', username)
  session.loggedIn = true
  session.username = username
}
api.interceptors.response.use((response) => response, (error) => {
  if (error.response?.status === 401 && error.config?.url !== '/auth/login') clearSession()
  return Promise.reject(error)
})
export function errorMessage(error, fallback = '操作失败，请稍后重试') {
  const detail = error.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) return detail.map((item) => item.msg).join('；')
  return fallback
}
export default api
