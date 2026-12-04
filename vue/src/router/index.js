import { createRouter, createWebHashHistory } from 'vue-router'
import { ElMessage } from 'element-plus'
import Layout from '@/layout/index.vue'
import { useUserStore } from '@/stores/user'
import { getToken } from '@/utils/auth'

/**
 * 动态路由：常量路由 + 登录后由后端菜单树注册的业务路由。
 *
 * 业务页面组件用 import.meta.glob 动态解析，因此 vue-crud 成员稍后补齐
 * src/views/wms/**、src/views/system/** 时无需改动本文件；
 * 解析不到视图的菜单会被跳过（并在控制台告警），不会让整个应用挂掉。
 */
const modules = import.meta.glob('../views/**/*.vue')

/** 常量路由（不依赖后端菜单） */
export const constantRoutes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/login/index.vue'),
    meta: { title: '登录', hidden: true }
  },
  {
    path: '/404',
    name: 'NotFound',
    component: () => import('@/views/404.vue'),
    meta: { title: '页面不存在', hidden: true, code: 404 }
  },
  {
    path: '/403',
    name: 'Forbidden',
    component: () => import('@/views/404.vue'),
    meta: { title: '无权访问', hidden: true, code: 403 }
  },
  {
    path: '/portal',
    name: 'Portal',
    component: () => import('@/views/portal/index.vue'),
    meta: { title: '我的工作台', hidden: true, portal: true }
  },
  {
    // AI 助手是普通用户也可用的独立页面（不套管理端布局）
    path: '/agent/chat',
    name: 'AgentChat',
    component: () => import('@/views/agent/chat.vue'),
    meta: { title: 'AI 仓储助手', hidden: true, portal: true }
  }
]

/** 菜单路径与常量路由重名时以常量路由为准，避免重复注册同一路径 */
const RESERVED_PATHS = new Set(['/', ...constantRoutes.map((r) => r.path)])

/** 已注册的动态顶层路由名，resetRouter 时逐个移除 */
const addedRouteNames = []
const CATCH_ALL_NAME = 'DynamicCatchAll'

/** 子路径以 / 开头视为绝对路径 */
function joinPath(base, path) {
  if (!path) return base || '/'
  if (String(path).startsWith('/')) return path
  if (!base || base === '/') return `/${path}`
  return `${String(base).replace(/\/+$/, '')}/${path}`
}

/** 后端 component 字符串 → 视图组件（找不到返回 null） */
export function resolveView(comp) {
  if (!comp || comp === 'Layout') return null
  const key = String(comp)
    .trim()
    .replace(/^@?\/?views\//, '')
    .replace(/^\/+/, '')
    .replace(/\.vue$/, '')
  if (!key) return null
  return modules[`../views/${key}.vue`] || null
}

/** 单条菜单 → 路由记录 */
function buildRoute(menu, basePath = '') {
  if (!menu || !menu.path) return null
  const fullPath = joinPath(basePath, menu.path)
  if (RESERVED_PATHS.has(fullPath)) return null

  const isLayout = menu.component === 'Layout'
  const component = isLayout ? Layout : resolveView(menu.component)
  if (!component) {
    console.warn(
      `[router] 菜单「${menu.meta?.title || menu.name || menu.path}」对应的视图不存在：` +
        `src/views/${menu.component}.vue，已跳过该路由`
    )
    return null
  }

  const children = Array.isArray(menu.children)
    ? menu.children.map((child) => buildRoute(child, fullPath)).filter(Boolean)
    : []
  // 布局容器没有可用子路由时整体跳过
  if (isLayout && !children.length) {
    // 子路由被常量路由覆盖（如 /agent/chat）属于正常情况，用 info 不打扰控制台
    console.info(`[router] 布局菜单「${menu.meta?.title || menu.path}」没有可注册的子路由，已跳过`)
    return null
  }

  const route = {
    path: menu.path,
    component,
    meta: { ...(menu.meta || {}) }
  }
  if (menu.name) route.name = menu.name
  if (menu.redirect) route.redirect = menu.redirect
  if (children.length) route.children = children
  return route
}

/** 菜单树 → 路由记录数组（meta 原样保留 title/icon/hidden/permission） */
export function buildRoutes(menus = []) {
  return (Array.isArray(menus) ? menus : []).map((menu) => buildRoute(menu, '')).filter(Boolean)
}

/** 移除上次注册的动态路由与兜底路由 */
export function resetRouter() {
  const names = addedRouteNames.splice(0, addedRouteNames.length)
  names.forEach((name) => {
    if (name && router.hasRoute(name)) router.removeRoute(name)
  })
  if (router.hasRoute(CATCH_ALL_NAME)) router.removeRoute(CATCH_ALL_NAME)
}

/** 注册动态路由；重复调用会先清理旧路由 */
export function registerRoutes(menus = []) {
  resetRouter()
  const routes = buildRoutes(menus)
  routes.forEach((route) => {
    router.addRoute(route)
    if (route.name) addedRouteNames.push(route.name)
  })
  router.addRoute({
    path: '/:pathMatch(.*)*',
    name: CATCH_ALL_NAME,
    redirect: '/404'
  })
  return routes
}

const router = createRouter({
  history: createWebHashHistory(),
  routes: constantRoutes,
  scrollBehavior: () => ({ top: 0 })
})

/**
 * 解析登录落地点：
 * 1. 普通用户 → /portal
 * 2. 管理端 → 菜单里的第一个可见菜单（且路由确实已注册）
 * 3. 都不可用时退化为第一个已注册业务路由，再不行用 /board/index
 */
export function resolveLandingPath(userStore) {
  if (!userStore) return '/login'
  if (userStore.isPortal) return '/portal'

  const known = RESERVED_PATHS
  const dynamicLeaves = router
    .getRoutes()
    .filter(
      (record) =>
        record.name &&
        !known.has(record.path) &&
        record.path !== '/:pathMatch(.*)*' &&
        (!record.children || record.children.length === 0)
    )

  const preferred = userStore.homePath
  if (preferred && dynamicLeaves.some((record) => record.path === preferred)) return preferred
  if (dynamicLeaves.length) return dynamicLeaves[0].path
  return preferred || '/board/index'
}

/** 生成登录页 redirect 参数（根路径不带） */
function loginTarget(to) {
  const full = to.fullPath || ''
  if (!full || full === '/' || full.startsWith('/login')) return { path: '/login', replace: true }
  return { path: '/login', query: { redirect: full }, replace: true }
}

router.beforeEach(async (to, from, next) => {
  const userStore = useUserStore()
  const hasToken = Boolean(userStore.token || getToken())

  // 1) 未登录
  if (!hasToken) {
    if (to.path === '/login') return next()
    return next(loginTarget(to))
  }

  // 2) 已登录但尚未加载用户信息 / 动态路由
  let justLoaded = false
  if (!userStore.routesLoaded) {
    try {
      await userStore.loadProfile()
    } catch (e) {
      userStore.reset()
      if (to.path === '/login') return next()
      return next(loginTarget(to))
    }
    if (userStore.isPortal) {
      // 普通用户不注册管理端路由，同时清掉可能残留的上一个账号的路由
      resetRouter()
    } else {
      registerRoutes(userStore.menus)
    }
    userStore.setRoutesLoaded(true)
    justLoaded = true
  }

  // 3) 已登录访问登录页 → 首页
  if (to.path === '/login') return next({ path: resolveLandingPath(userStore), replace: true })

  // 4) 根路径由守卫决定落地页
  if (to.path === '/') return next({ path: resolveLandingPath(userStore), replace: true })

  // 5) 刚注册完路由，需要对原目标再解析一次
  if (justLoaded) {
    // 目标视图缺失时动态路由不会注册，这里退化为落地点，避免直接落到 404
    if (router.resolve(to.fullPath).name === CATCH_ALL_NAME) {
      const landing = resolveLandingPath(userStore)
      if (landing && landing !== to.path) return next({ path: landing, replace: true })
    }
    return next({ ...to, replace: true })
  }

  // 6) 普通用户只能访问前台相关页面
  if (userStore.isPortal) {
    const allowed =
      ['/404', '/403'].includes(to.path) || to.matched.some((record) => record.meta?.portal)
    if (!allowed) return next({ path: '/portal', replace: true })
  }

  // 7) 页面级权限
  const permission = to.meta?.permission
  if (permission && !userStore.hasPerm(permission)) {
    return next({ path: '/403', replace: true })
  }

  next()
})

router.afterEach((to) => {
  const title = to.meta?.title
  document.title = title ? `${title} · 智能仓储 WMS` : '智能仓储 WMS'
})

router.onError((error) => {
  if (error && /Loading chunk|Failed to fetch dynamically imported module|Importing a module script failed/i.test(error.message || '')) {
    ElMessage.error('页面资源加载失败，请刷新后重试')
  }
})

export default router
