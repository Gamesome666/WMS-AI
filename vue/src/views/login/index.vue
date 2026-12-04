<template>
  <div class="login-page">
    <!-- 左侧品牌区 -->
    <section class="brand-panel">
      <div class="brand-glow brand-glow-a" />
      <div class="brand-glow brand-glow-b" />
      <div class="brand-grid" />

      <div class="brand-content">
        <div class="brand-logo">
          <el-icon :size="22"><Box /></el-icon>
          <span>智能仓储 WMS</span>
        </div>

        <h1 class="brand-title">
          让仓储作业<br />
          <span class="brand-highlight">从单据到库存全链路可控</span>
        </h1>
        <p class="brand-desc">
          覆盖入库、出库、移库、盘点、冻结的完整单据流，实时库存与多 Agent 协同助手，
          把「查库存、核单据、看趋势」压缩成一句提问。
        </p>

        <ul class="brand-features">
          <li v-for="item in features" :key="item.title">
            <div class="feature-icon">
              <el-icon :size="16"><component :is="item.icon" /></el-icon>
            </div>
            <div class="feature-text">
              <span class="feature-title">{{ item.title }}</span>
              <span class="feature-desc">{{ item.desc }}</span>
            </div>
          </li>
        </ul>

        <div class="brand-footer">多 Agent 协同 · 实时库存 · 全流程留痕</div>
      </div>
    </section>

    <!-- 右侧登录卡片 -->
    <section class="form-panel">
      <div class="login-card">
        <div class="card-head">
          <div class="card-logo">
            <el-icon :size="20"><Box /></el-icon>
          </div>
          <h2 class="card-title">账号登录</h2>
          <p class="card-subtitle">请使用管理员分配的账号进入系统</p>
        </div>

        <el-form
          ref="formRef"
          :model="form"
          :rules="rules"
          label-position="top"
          size="large"
          class="login-form"
          @keyup.enter="onSubmit"
        >
          <el-form-item label="用户名" prop="username">
            <el-input v-model.trim="form.username" placeholder="请输入用户名" clearable autocomplete="username">
              <template #prefix>
                <el-icon><User /></el-icon>
              </template>
            </el-input>
          </el-form-item>

          <el-form-item label="密码" prop="password">
            <el-input
              v-model="form.password"
              type="password"
              placeholder="请输入密码"
              show-password
              autocomplete="current-password"
            >
              <template #prefix>
                <el-icon><Lock /></el-icon>
              </template>
            </el-input>
          </el-form-item>

          <el-button type="primary" class="submit-btn" :loading="loading" @click="onSubmit">
            {{ loading ? '正在登录…' : '登 录' }}
          </el-button>
        </el-form>

        <div class="demo-block">
          <div class="demo-title">
            <el-icon><MagicStick /></el-icon>
            <span>演示账号（点击自动填充）</span>
          </div>
          <div class="demo-list">
            <button
              v-for="account in demoAccounts"
              :key="account.username"
              class="demo-item"
              type="button"
              @click="fillAccount(account)"
            >
              <span class="demo-role">{{ account.role }}</span>
              <span class="demo-name">{{ account.username }} / {{ account.password }}</span>
            </button>
          </div>
        </div>

        <p class="card-foot">© {{ year }} 智能仓储 WMS · 教学演示环境</p>
      </div>
    </section>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { resolveLandingPath, registerRoutes } from '@/router'
import { useUserStore } from '@/stores/user'

defineOptions({ name: 'Login' })

const router = useRouter()
const route = useRoute()
const userStore = useUserStore()

const year = new Date().getFullYear()
const loading = ref(false)
const formRef = ref(null)

const form = reactive({ username: '', password: '' })

const rules = {
  username: [
    { required: true, message: '请输入用户名', trigger: 'blur' },
    { min: 3, max: 32, message: '用户名长度 3 ~ 32 位', trigger: 'blur' }
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 6, max: 32, message: '密码长度 6 ~ 32 位', trigger: 'blur' }
  ]
}

const features = [
  { icon: 'Tickets', title: '全流程单据', desc: '入库 / 出库 / 移库 / 盘点 / 冻结一张网' },
  { icon: 'DataLine', title: '实时库存', desc: '批次、库位、可用量随时可查' },
  { icon: 'Cpu', title: '多 Agent 助手', desc: '一句话问库存、查单据、要建议' }
]

const demoAccounts = [
  { role: '管理员', username: 'admin', password: '123456' },
  { role: '仓管员', username: 'keeper', password: '123456' },
  { role: '普通用户', username: 'user', password: '123456' }
]

function fillAccount(account) {
  form.username = account.username
  form.password = account.password
  formRef.value?.clearValidate()
}

/** 普通用户不允许被 redirect 到管理端路径 */
/** 把 "/path?k=v&k2=v2" 拆成 Vue Router 能正确识别的 { path, query }。 */
function toRouteLocation(target) {
  const raw = String(target || '/')
  const idx = raw.indexOf('?')
  if (idx < 0) return { path: raw }
  const path = raw.slice(0, idx) || '/'
  const query = {}
  new URLSearchParams(raw.slice(idx + 1)).forEach((v, k) => {
    query[k] = v
  })
  return { path, query }
}

function normalizeTarget(redirect) {  const portalPaths = ['/portal', '/agent/chat', '/404', '/403']
  if (!userStore.isPortal) return redirect
  return portalPaths.some((p) => redirect === p || redirect.startsWith(`${p}/`)) ? redirect : '/portal'
}

async function onSubmit() {
  if (loading.value) return
  if (!formRef.value) return
  try {
    await formRef.value.validate()
  } catch (e) {
    return
  }
  loading.value = true
  try {
    await userStore.login({ username: form.username, password: form.password })
    // 立即加载角色/权限/菜单，才能判断是管理端还是普通用户前台
    await userStore.loadProfile()
    // 先注册动态路由再跳转，避免目标路由尚未存在导致的首帧 404
    if (!userStore.isPortal) {
      registerRoutes(userStore.menus)
      userStore.setRoutesLoaded(true)
    }
    ElMessage.success(`欢迎回来，${userStore.displayName}`)
    const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : ''
    // 有 redirect 则回跳原页面；否则普通用户进前台，管理员交给守卫解析首个可见菜单
    const target = redirect.startsWith('/')
      ? normalizeTarget(redirect)
      : userStore.isPortal
        ? '/portal'
        : resolveLandingPath(userStore)
    // 深链可能带 query（如 /base/category?keyword=c00103），必须显式拆成 path + query，
    // 否则 Vue Router 会把 "?keyword=…" 当成路径的一部分，报 No match found。
    await router.replace(toRouteLocation(target))
  } catch (e) {
    // 登录失败提示由 request 层统一弹出，这里只负责结束 loading
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-page {
  display: flex;
  min-height: 100vh;
  background: #f5f7fa;
}

/* ------------------------------ 左侧品牌区 ------------------------------ */
.brand-panel {
  position: relative;
  flex: 1 1 56%;
  min-width: 0;
  overflow: hidden;
  display: flex;
  align-items: center;
  padding: 56px 64px;
  background: linear-gradient(150deg, #0b1220 0%, #111c34 42%, #16244a 72%, #1e3a8a 100%);
  color: #e2e8f0;
}
.brand-glow {
  position: absolute;
  border-radius: 50%;
  filter: blur(70px);
  pointer-events: none;
}
.brand-glow-a {
  width: 420px;
  height: 420px;
  top: -120px;
  left: -80px;
  background: rgba(37, 99, 235, 0.45);
}
.brand-glow-b {
  width: 360px;
  height: 360px;
  right: -100px;
  bottom: -120px;
  background: rgba(14, 165, 233, 0.28);
}
.brand-grid {
  position: absolute;
  inset: 0;
  background-image: linear-gradient(rgba(148, 163, 184, 0.08) 1px, transparent 1px),
    linear-gradient(90deg, rgba(148, 163, 184, 0.08) 1px, transparent 1px);
  background-size: 44px 44px;
  mask-image: radial-gradient(circle at 30% 40%, #000 0%, transparent 78%);
  pointer-events: none;
}
.brand-content {
  position: relative;
  z-index: 1;
  max-width: 520px;
}
.brand-logo {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  padding: 8px 14px;
  border-radius: 10px;
  background: rgba(148, 163, 184, 0.12);
  border: 1px solid rgba(148, 163, 184, 0.22);
  color: #e2e8f0;
  font-size: 14px;
  font-weight: 600;
  letter-spacing: 0.5px;
}
.brand-title {
  margin: 30px 0 0;
  font-size: 40px;
  line-height: 1.28;
  font-weight: 700;
  letter-spacing: 0.5px;
  color: #f8fafc;
}
.brand-highlight {
  background: linear-gradient(96deg, #60a5fa, #93c5fd 55%, #e0f2fe);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}
.brand-desc {
  margin: 18px 0 0;
  max-width: 460px;
  font-size: 14px;
  line-height: 1.85;
  color: #94a3b8;
}
.brand-features {
  list-style: none;
  margin: 34px 0 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.brand-features li {
  display: flex;
  align-items: center;
  gap: 12px;
}
.feature-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  flex-shrink: 0;
  border-radius: 9px;
  background: rgba(37, 99, 235, 0.18);
  border: 1px solid rgba(96, 165, 250, 0.3);
  color: #93c5fd;
}
.feature-text {
  display: flex;
  flex-direction: column;
  line-height: 1.4;
}
.feature-title {
  font-size: 13.5px;
  font-weight: 600;
  color: #e2e8f0;
}
.feature-desc {
  font-size: 12px;
  color: #7b8fa8;
  margin-top: 2px;
}
.brand-footer {
  margin-top: 46px;
  font-size: 11.5px;
  letter-spacing: 2px;
  color: #475569;
  text-transform: uppercase;
}

/* ------------------------------ 右侧登录卡片 ------------------------------ */
.form-panel {
  flex: 0 0 44%;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 40px 32px;
}
.login-card {
  width: 100%;
  max-width: 392px;
  padding: 34px 34px 26px;
  background: #fff;
  border-radius: 16px;
  box-shadow: 0 12px 40px rgba(15, 23, 42, 0.08), 0 1px 3px rgba(15, 23, 42, 0.05);
}
.card-head {
  text-align: center;
  margin-bottom: 22px;
}
.card-logo {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  border-radius: 12px;
  background: linear-gradient(135deg, #2563eb, #1d4ed8);
  color: #fff;
  box-shadow: 0 6px 16px rgba(37, 99, 235, 0.35);
}
.card-title {
  margin: 14px 0 0;
  font-size: 20px;
  font-weight: 600;
  color: #0f172a;
}
.card-subtitle {
  margin: 6px 0 0;
  font-size: 12.5px;
  color: #94a3b8;
}
.login-form :deep(.el-form-item) {
  margin-bottom: 18px;
}
.login-form :deep(.el-form-item__label) {
  font-size: 12.5px;
  color: #64748b;
  padding-bottom: 4px;
}
.submit-btn {
  width: 100%;
  height: 42px;
  margin-top: 4px;
  font-size: 14px;
  letter-spacing: 3px;
  border-radius: 8px;
  box-shadow: 0 6px 16px rgba(37, 99, 235, 0.28);
}

.demo-block {
  margin-top: 24px;
  padding-top: 18px;
  border-top: 1px dashed #e2e8f0;
}
.demo-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: #94a3b8;
  margin-bottom: 10px;
}
.demo-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.demo-item {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
  padding: 7px 10px;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  background: #f8fafc;
  cursor: pointer;
  transition: all 0.16s ease;
  text-align: left;
}
.demo-item:hover {
  border-color: #bfdbfe;
  background: #eff6ff;
  transform: translateY(-1px);
}
.demo-role {
  font-size: 11px;
  color: #2563eb;
  font-weight: 600;
}
.demo-name {
  font-size: 11.5px;
  color: #64748b;
  font-family: Consolas, Monaco, monospace;
}
.card-foot {
  margin: 22px 0 0;
  text-align: center;
  font-size: 11px;
  color: #cbd5e1;
}

@media (max-width: 980px) {
  .brand-panel {
    display: none;
  }
  .form-panel {
    flex: 1 1 100%;
  }
}
</style>
