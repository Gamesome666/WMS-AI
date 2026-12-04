import { http } from '@/utils/request'

/**
 * 系统管理接口（严格对齐 docs/04-接口契约.md 第 2 章）
 * request 层已解包：await 得到的就是后端 data。
 */

/** 用户 /api/system/user */
export const userApi = {
  page: (params) => http.get('/system/user/page', params),
  detail: (userId) => http.get(`/system/user/${userId}`),
  save: (data) => http.post('/system/user', data),
  update: (data) => http.put('/system/user', data),
  remove: (userId) => http.del(`/system/user/${userId}`),
  // PUT /{userId}/status?status=0|1
  changeStatus: (userId, status) => http.put(`/system/user/${userId}/status`, null, { params: { status } }),
  // PUT /{userId}/resetPassword  body {password}
  resetPassword: (userId, password) => http.put(`/system/user/${userId}/resetPassword`, { password })
}

/** 角色 /api/system/role */
export const roleApi = {
  page: (params) => http.get('/system/role/page', params),
  // 全部启用角色，下拉用，data 为数组
  list: () => http.get('/system/role/list'),
  detail: (roleId) => http.get(`/system/role/${roleId}`),
  save: (data) => http.post('/system/role', data),
  update: (data) => http.put('/system/role', data),
  remove: (roleId) => http.del(`/system/role/${roleId}`),
  // 已分配菜单 id 数组
  menuIds: (roleId) => http.get(`/system/role/${roleId}/menuIds`),
  // 全量覆盖分配
  saveMenus: (roleId, menuIds) => http.put(`/system/role/${roleId}/menus`, { menuIds })
}

/** 菜单 /api/system/menu */
export const menuApi = {
  tree: () => http.get('/system/menu/tree'),
  detail: (menuId) => http.get(`/system/menu/${menuId}`),
  save: (data) => http.post('/system/menu', data),
  update: (data) => http.put('/system/menu', data),
  remove: (menuId) => http.del(`/system/menu/${menuId}`)
}
