import axios from 'axios'
import { ElMessage } from 'element-plus'
import { getToken, clearAuth } from './auth'

/**
 * 统一请求层。
 * 契约：后端返回 { code, msg, data }；本层在 code===200 时直接返回 data，
 * 其余情况统一提示并 reject，视图里只需处理正常数据与 try/catch。
 */
const service = axios.create({
  baseURL: '/api',
  timeout: 30000,
  headers: { 'Content-Type': 'application/json;charset=utf-8' }
})

let redirecting = false

function toLogin() {
  if (redirecting) return
  redirecting = true
  clearAuth()
  const current = window.location.hash.replace(/^#/, '') || ''
  const target = current && !current.startsWith('/login') ? `?redirect=${encodeURIComponent(current)}` : ''
  window.location.href = `/#/login${target}`
  setTimeout(() => {
    redirecting = false
  }, 1200)
}

service.interceptors.request.use(
  (config) => {
    const token = getToken()
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  (error) => Promise.reject(error)
)

service.interceptors.response.use(
  (response) => {
    const body = response.data
    // 文件流等非标准体直接放行
    if (!body || typeof body !== 'object' || body.code === undefined) {
      return body
    }
    if (body.code === 200) {
      return body.data
    }
    if (body.code === 401) {
      ElMessage.error(body.msg || '登录已失效，请重新登录')
      toLogin()
      return Promise.reject(new Error(body.msg || '未登录'))
    }
    ElMessage.error(body.msg || '请求失败')
    return Promise.reject(new Error(body.msg || '请求失败'))
  },
  (error) => {
    const status = error?.response?.status
    const body = error?.response?.data
    if (status === 401) {
      ElMessage.error(body?.msg || '登录已失效，请重新登录')
      toLogin()
      return Promise.reject(error)
    }
    if (status === 404) {
      ElMessage.error('接口不存在')
    } else if (error.code === 'ECONNABORTED') {
      ElMessage.error('请求超时，请稍后重试')
    } else if (!error.response) {
      ElMessage.error('无法连接后端服务，请确认 Java 服务已启动')
    } else {
      ElMessage.error(body?.msg || `请求异常(${status})`)
    }
    return Promise.reject(error)
  }
)

export default service

export const http = {
  get: (url, params, config = {}) => service.get(url, { params, ...config }),
  post: (url, data, config = {}) => service.post(url, data, config),
  put: (url, data, config = {}) => service.put(url, data, config),
  del: (url, params, config = {}) => service.delete(url, { params, ...config })
}
