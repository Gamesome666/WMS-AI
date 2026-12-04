import { http } from '@/utils/request'

/**
 * 认证接口（Java · /api/auth）
 * 说明：request.js 已解包 { code, msg, data }，这里返回的即是契约中的 data。
 */

/** 登录 → { token, tokenType, expiresIn, user } */
export function login(data) {
  return http.post('/auth/login', data)
}

/** 当前用户信息 + 角色 + 权限 → { user, roles, permissions } */
export function getInfo() {
  return http.get('/auth/info')
}

/** 当前用户可见的菜单路由树 */
export function getMenus() {
  return http.get('/auth/menus')
}

/** 退出登录（Token 拉黑） */
export function logout() {
  return http.post('/auth/logout')
}

/** 修改本人密码 → body { oldPassword, newPassword } */
export function changePassword(data) {
  return http.put('/auth/password', data)
}

export default { login, getInfo, getMenus, logout, changePassword }
