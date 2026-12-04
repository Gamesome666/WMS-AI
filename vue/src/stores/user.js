import { defineStore } from 'pinia'
import { login as loginApi, logout as logoutApi, getInfo, getMenus } from '@/api/auth'
import { getToken, setToken, clearAuth, getStoredUser, setStoredUser } from '@/utils/auth'

/** 管理端角色：不含这两个角色都视为普通用户（走 /portal 前台） */
const ADMIN_ROLES = ['admin', 'keeper']

/** 拼接菜单路径：子路径以 / 开头视为绝对路径 */
function joinPath(base, path) {
  if (!path) return base || '/'
  if (String(path).startsWith('/')) return path
  if (!base || base === '/') return `/${path}`
  return `${String(base).replace(/\/+$/, '')}/${path}`
}

/** 深度优先找第一个可见叶子菜单的完整路径 */
function findFirstVisiblePath(menus, base = '') {
  for (const menu of menus || []) {
    if (!menu || menu.meta?.hidden) continue
    const full = joinPath(base, menu.path)
    if (Array.isArray(menu.children) && menu.children.length) {
      const child = findFirstVisiblePath(menu.children, full)
      if (child) return child
      continue
    }
    if (menu.component && menu.component !== 'Layout') return full
  }
  return ''
}

/** 组件名归一化：去掉 views/ 前缀与 .vue 后缀 */
function normalizeComponent(comp) {
  return String(comp || '')
    .trim()
    .replace(/^@?\/?views\//, '')
    .replace(/^\/+/, '')
    .replace(/\.vue$/, '')
}

/** 按条件深度优先查找菜单，返回完整路径 */
function searchMenuPath(menus, matcher, base = '') {
  for (const menu of menus || []) {
    if (!menu) continue
    const full = joinPath(base, menu.path)
    if (matcher(menu, full)) return full
    const child = searchMenuPath(menu.children, matcher, full)
    if (child) return child
  }
  return ''
}

const stored = getStoredUser() || {}

export const useUserStore = defineStore('user', {
  state: () => ({
    token: getToken(),
    user: stored.user || null,
    roles: Array.isArray(stored.roles) ? stored.roles : [],
    permissions: Array.isArray(stored.permissions) ? stored.permissions : [],
    menus: [],
    routesLoaded: false,
    profileReady: false
  }),

  getters: {
    /** 普通用户（无 admin / keeper 角色）→ 只进前台 */
    isPortal(state) {
      return !state.roles.some((r) => ADMIN_ROLES.includes(r))
    },
    displayName(state) {
      return state.user?.nickname || state.user?.username || '未登录'
    },
    avatarText(state) {
      const name = state.user?.nickname || state.user?.username || 'U'
      return String(name).slice(0, 1).toUpperCase()
    },
    roleText(state) {
      if (!state.roles.length) return state.isPortal ? '普通用户' : '管理员'
      return state.roles
        .map((r) => ({ admin: '系统管理员', keeper: '仓管员', user: '普通用户' })[r] || r)
        .join(' / ')
    },
    /** 登录后 / 访问 '/' 时的落地页：管理端优先看板，其次第一个可见菜单 */
    homePath(state) {
      const isAdmin = state.roles.some((r) => ADMIN_ROLES.includes(r))
      if (!isAdmin) return '/portal'
      const dashboard = searchMenuPath(
        state.menus,
        (menu) => normalizeComponent(menu.component) === 'dashboard/index'
      )
      if (dashboard) return dashboard
      return findFirstVisiblePath(state.menus) || '/board/index'
    }
  },

  actions: {
    persist() {
      setStoredUser({
        user: this.user,
        roles: this.roles,
        permissions: this.permissions
      })
    },

    /** 登录：仅存 token 与基础用户信息，角色/权限/菜单由 loadProfile 拉取 */
    async login(form) {
      const data = await loginApi(form)
      const token = data?.token || ''
      this.token = token
      setToken(token)
      this.user = data?.user || { username: form?.username }
      this.roles = []
      this.permissions = []
      this.menus = []
      this.routesLoaded = false
      this.profileReady = false
      this.persist()
      return data
    },

    /** 并行拉取用户信息与菜单树；profileReady 后重复调用直接复用（force 可强制刷新） */
    async loadProfile(force = false) {
      if (this.profileReady && !force) return this.user
      const [info, menus] = await Promise.all([
        getInfo(),
        // 普通用户可能没有菜单权限，菜单失败不阻断登录
        getMenus().catch(() => [])
      ])
      this.user = info?.user || this.user
      this.roles = Array.isArray(info?.roles) ? info.roles : []
      this.permissions = Array.isArray(info?.permissions) ? info.permissions : []
      this.menus = Array.isArray(menus) ? menus : []
      this.profileReady = true
      this.persist()
      return this.user
    },

    /** 退出：先通知后端拉黑 Token，无论成败都清理本地 */
    async logout() {
      try {
        await logoutApi()
      } catch (e) {
        // 网络异常也要让本地退出，忽略接口错误
      }
      this.reset()
    },

    /** 清空登录态（不调接口） */
    reset() {
      clearAuth()
      this.token = ''
      this.user = null
      this.roles = []
      this.permissions = []
      this.menus = []
      this.routesLoaded = false
      this.profileReady = false
    },

    /** 权限判定：admin 直通、支持通配符、支持数组（任一命中） */
    hasPerm(perm) {
      if (!perm) return true
      if (Array.isArray(perm)) return perm.some((p) => this.hasPerm(p))
      if (this.roles.includes('admin')) return true
      const list = this.permissions || []
      if (list.includes('*') || list.includes('*:*:*')) return true
      return list.includes(perm)
    },

    /**
     * 按后端菜单里的 component 找真实路径（菜单路径由后端决定，不能硬编码）。
     * 例：findMenuPath(['wms/inbound/index']) → '/order/inbound'
     */
    findMenuPath(components) {
      const wanted = (Array.isArray(components) ? components : [components])
        .map(normalizeComponent)
        .filter(Boolean)
      if (!wanted.length) return ''
      return searchMenuPath(this.menus, (menu) => wanted.includes(normalizeComponent(menu.component)))
    },

    setRoutesLoaded(value = true) {
      this.routesLoaded = value
    }
  }
})

export default useUserStore

