<template>
  <div class="portal">
    <header class="portal-header">
      <div class="brand">
        <div class="brand-mark">
          <el-icon :size="18"><Box /></el-icon>
        </div>
        <div class="brand-text">
          <span class="brand-name">智能仓储 WMS</span>
          <span class="brand-sub">我的工作台</span>
        </div>
      </div>
      <div class="header-right">
        <el-button text class="header-link" @click="openChat()">
          <el-icon><Cpu /></el-icon>
          <span>AI 助手</span>
        </el-button>
        <div class="user-chip" @click="profileVisible = true">
          <el-avatar :size="28" class="user-avatar">{{ userStore.avatarText }}</el-avatar>
          <span class="user-name">{{ userStore.displayName }}</span>
        </div>
        <el-button text class="header-link logout" @click="handleLogout">
          <el-icon><SwitchButton /></el-icon>
          <span>退出</span>
        </el-button>
      </div>
    </header>

    <main class="portal-body">
      <!-- 欢迎卡 -->
      <section class="welcome">
        <div class="welcome-glow" />
        <div class="welcome-main">
          <div class="welcome-tag">{{ greeting }}，欢迎回来</div>
          <h1 class="welcome-title">
            {{ userStore.displayName }}
            <el-tag size="small" effect="dark" class="welcome-role">{{ userStore.roleText }}</el-tag>
          </h1>
          <p class="welcome-desc">
            今天 {{ todayText }}。仓储相关的查询、单据核对与库存分析，都可以直接交给 AI 助手，
            无需逐个菜单翻找。
          </p>
          <div class="welcome-actions">
            <el-button type="primary" size="large" @click="openChat()">
              <el-icon><ChatDotRound /></el-icon>
              <span>打开 AI 仓储助手</span>
            </el-button>
            <el-button size="large" class="ghost-btn" @click="profileVisible = true">
              <el-icon><User /></el-icon>
              <span>查看我的资料</span>
            </el-button>
          </div>
        </div>
        <div class="welcome-meta">
          <div class="meta-item">
            <span class="meta-label">登录账号</span>
            <span class="meta-value">{{ userStore.user?.username || '—' }}</span>
          </div>
          <div class="meta-item">
            <span class="meta-label">所属部门</span>
            <span class="meta-value">{{ userStore.user?.deptName || '未分配' }}</span>
          </div>
          <div class="meta-item">
            <span class="meta-label">角色</span>
            <span class="meta-value">{{ userStore.roleText }}</span>
          </div>
          <div class="meta-item">
            <span class="meta-label">可用权限</span>
            <span class="meta-value">{{ userStore.permissions.length }} 项</span>
          </div>
        </div>
      </section>

      <!-- 功能入口 -->
      <section class="feature-grid">
        <article class="feature-card primary" @click="openChat()">
          <div class="feature-icon"><el-icon :size="22"><Cpu /></el-icon></div>
          <h2 class="feature-title">AI 仓储助手</h2>
          <p class="feature-desc">
            多 Agent 协同：查实时库存、核对单据、分析趋势，一句提问直达结果。
          </p>
          <div class="feature-foot">
            <span class="feature-status ready">已开通</span>
            <span class="feature-go">进入对话 <el-icon><ArrowRight /></el-icon></span>
          </div>
        </article>

        <article class="feature-card" :class="{ disabled: !canQueryStock }" @click="openStock">
          <div class="feature-icon"><el-icon :size="22"><Search /></el-icon></div>
          <h2 class="feature-title">库存查询</h2>
          <p class="feature-desc">
            按商品、仓库、批次查看实时库存与可用量。需要管理员为账号分配库存查看权限。
          </p>
          <div class="feature-foot">
            <span class="feature-status" :class="canQueryStock ? 'ready' : 'locked'">
              {{ canQueryStock ? '已开通' : '未开通' }}
            </span>
            <span class="feature-go">
              {{ canQueryStock ? '去查询' : '联系管理员' }}
              <el-icon><ArrowRight /></el-icon>
            </span>
          </div>
        </article>

        <article class="feature-card" @click="profileVisible = true">
          <div class="feature-icon"><el-icon :size="22"><User /></el-icon></div>
          <h2 class="feature-title">个人资料</h2>
          <p class="feature-desc">
            查看账号信息、所属部门与当前角色；如需调整权限请联系系统管理员。
          </p>
          <div class="feature-foot">
            <span class="feature-status info">账号信息</span>
            <span class="feature-go">查看详情 <el-icon><ArrowRight /></el-icon></span>
          </div>
        </article>
      </section>

      <!-- 快捷提问 -->
      <section class="quick">
        <div class="quick-head">
          <span class="quick-title">试着这样问</span>
          <span class="quick-sub">点击即可带着问题进入 AI 助手</span>
        </div>
        <div class="quick-list">
          <button
            v-for="item in quickQuestions"
            :key="item"
            type="button"
            class="quick-item"
            @click="openChat(item)"
          >
            <el-icon><ChatLineRound /></el-icon>
            <span>{{ item }}</span>
          </button>
        </div>
      </section>

      <footer class="portal-foot">
        智能仓储 WMS · 普通用户工作台 · 如需管理端功能请联系管理员开通角色
      </footer>
    </main>

    <el-dialog v-model="profileVisible" title="个人资料" width="440px">
      <el-descriptions :column="1" border size="small">
        <el-descriptions-item label="用户名">{{ userStore.user?.username || '—' }}</el-descriptions-item>
        <el-descriptions-item label="昵称">{{ userStore.user?.nickname || '—' }}</el-descriptions-item>
        <el-descriptions-item label="部门">{{ userStore.user?.deptName || '未分配' }}</el-descriptions-item>
        <el-descriptions-item label="角色">{{ userStore.roleText }}</el-descriptions-item>
        <el-descriptions-item label="邮箱">{{ userStore.user?.email || '—' }}</el-descriptions-item>
        <el-descriptions-item label="手机">{{ userStore.user?.phone || '—' }}</el-descriptions-item>
      </el-descriptions>
      <p class="dialog-tip">
        账号与权限的调整由系统管理员维护，如需增加库存、单据等模块的访问权限，请联系管理员。
      </p>
      <template #footer>
        <el-button @click="profileVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useUserStore } from '@/stores/user'

defineOptions({ name: 'Portal' })

const router = useRouter()
const userStore = useUserStore()
const profileVisible = ref(false)

// 本页面只读取登录态中已有的数据，不发起任何业务请求，避免普通用户因权限不足出现空白页
const canQueryStock = computed(() => userStore.hasPerm('wms:stock:list'))

const quickQuestions = [
  '中央仓的充电器还够不够？不够给补货建议',
  '近 7 天出入库趋势怎么样',
  '哪些商品快过期了',
  '查一下待审核的入库单'
]

const greeting = computed(() => {
  const hour = new Date().getHours()
  if (hour < 6) return '凌晨好'
  if (hour < 9) return '早上好'
  if (hour < 12) return '上午好'
  if (hour < 14) return '中午好'
  if (hour < 18) return '下午好'
  return '晚上好'
})

const todayText = computed(() => {
  try {
    return new Intl.DateTimeFormat('zh-CN', {
      year: 'numeric',
      month: 'long',
      day: 'numeric',
      weekday: 'long'
    }).format(new Date())
  } catch (e) {
    return new Date().toLocaleDateString()
  }
})

function openChat(question) {
  const query = question ? { q: question } : {}
  router.push({ path: '/agent/chat', query })
}

function openStock() {
  if (!canQueryStock.value) {
    ElMessage.warning('库存查询需要管理员分配权限，请联系管理员开通')
    return
  }
  // 库存页路径由后端菜单决定（component = wms/stock/index），这里按菜单解析后兜底
  const byMenu = userStore.findMenuPath(['wms/stock/index'])
  const candidates = ['/stock/list', '/wms/stock/index']
  const routes = router.getRoutes()
  const target =
    (byMenu && routes.some((record) => record.path === byMenu) ? byMenu : '') ||
    routes.find((record) => candidates.includes(record.path))?.path ||
    ''
  if (target) router.push(target)
  else ElMessage.warning('库存查询页面暂未开放，请联系管理员')
}

async function handleLogout() {
  try {
    await ElMessageBox.confirm('确认退出当前账号？', '退出登录', {
      type: 'warning',
      confirmButtonText: '退出',
      cancelButtonText: '取消'
    })
  } catch (e) {
    return
  }
  await userStore.logout()
  ElMessage.success('已退出登录')
  router.replace('/login')
}
</script>

<style scoped>
.portal {
  min-height: 100vh;
  background: #f5f7fa;
}
.portal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  height: 62px;
  padding: 0 28px;
  background: #fff;
  border-bottom: 1px solid #e8edf3;
  position: sticky;
  top: 0;
  z-index: 20;
}
.brand {
  display: flex;
  align-items: center;
  gap: 10px;
}
.brand-mark {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border-radius: 9px;
  background: linear-gradient(135deg, #2563eb, #1d4ed8);
  color: #fff;
  box-shadow: 0 3px 10px rgba(37, 99, 235, 0.32);
}
.brand-text {
  display: flex;
  flex-direction: column;
  line-height: 1.25;
}
.brand-name {
  font-size: 14px;
  font-weight: 600;
  color: #0f172a;
}
.brand-sub {
  font-size: 11px;
  color: #94a3b8;
}
.header-right {
  display: flex;
  align-items: center;
  gap: 6px;
}
.header-link {
  color: #475569;
  font-size: 13px;
}
.header-link:hover {
  color: #2563eb;
}
.user-chip {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 4px 10px 4px 4px;
  border-radius: 999px;
  cursor: pointer;
  transition: background 0.15s ease;
}
.user-chip:hover {
  background: #f1f5f9;
}
.user-avatar {
  background: linear-gradient(135deg, #2563eb, #1d4ed8);
  color: #fff;
  font-size: 12px;
  font-weight: 600;
}
.user-name {
  font-size: 13px;
  color: #1e293b;
  max-width: 120px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.logout {
  color: #94a3b8;
}

.portal-body {
  max-width: 1180px;
  margin: 0 auto;
  padding: 22px 24px 40px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

/* 欢迎卡 */
.welcome {
  position: relative;
  display: flex;
  justify-content: space-between;
  gap: 28px;
  padding: 32px 34px;
  border-radius: 16px;
  overflow: hidden;
  background: linear-gradient(135deg, #0f172a 0%, #16244a 48%, #1d4ed8 100%);
  color: #e2e8f0;
  box-shadow: 0 10px 26px rgba(15, 23, 42, 0.16);
}
.welcome-glow {
  position: absolute;
  width: 360px;
  height: 360px;
  right: -90px;
  top: -140px;
  border-radius: 50%;
  background: rgba(56, 189, 248, 0.28);
  filter: blur(60px);
}
.welcome-main {
  position: relative;
  z-index: 1;
  min-width: 0;
  flex: 1;
}
.welcome-tag {
  font-size: 12.5px;
  color: #93c5fd;
  letter-spacing: 1px;
}
.welcome-title {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 10px 0 0;
  font-size: 26px;
  font-weight: 600;
  color: #f8fafc;
}
.welcome-role {
  background: rgba(148, 163, 184, 0.22) !important;
  border-color: transparent !important;
  color: #e2e8f0 !important;
  font-weight: 400;
}
.welcome-desc {
  margin: 12px 0 0;
  max-width: 560px;
  font-size: 13px;
  line-height: 1.85;
  color: #94a3b8;
}
.welcome-actions {
  display: flex;
  gap: 10px;
  margin-top: 22px;
  flex-wrap: wrap;
}
.ghost-btn {
  background: rgba(226, 232, 240, 0.1) !important;
  border-color: rgba(148, 163, 184, 0.3) !important;
  color: #e2e8f0 !important;
}
.ghost-btn:hover {
  background: rgba(226, 232, 240, 0.18) !important;
  color: #fff !important;
}
.welcome-meta {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: repeat(2, minmax(130px, 1fr));
  gap: 14px 22px;
  align-content: center;
  padding-left: 26px;
  border-left: 1px solid rgba(148, 163, 184, 0.2);
}
.meta-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.meta-label {
  font-size: 11.5px;
  color: #64748b;
}
.meta-value {
  font-size: 14px;
  font-weight: 500;
  color: #f1f5f9;
}

/* 功能卡片 */
.feature-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
}
.feature-card {
  position: relative;
  padding: 20px 20px 16px;
  background: #fff;
  border-radius: 12px;
  border: 1px solid transparent;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
  cursor: pointer;
  transition: transform 0.18s ease, box-shadow 0.18s ease, border-color 0.18s ease;
}
.feature-card:hover {
  transform: translateY(-2px);
  border-color: #dbeafe;
  box-shadow: 0 10px 24px rgba(15, 23, 42, 0.1);
}
.feature-card.primary {
  background: linear-gradient(180deg, #ffffff 0%, #f5f9ff 100%);
  border-color: #dbeafe;
}
.feature-card.disabled {
  opacity: 0.82;
}
.feature-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 42px;
  height: 42px;
  border-radius: 11px;
  background: #eff6ff;
  color: #2563eb;
}
.feature-card.primary .feature-icon {
  background: linear-gradient(135deg, #2563eb, #1d4ed8);
  color: #fff;
  box-shadow: 0 4px 12px rgba(37, 99, 235, 0.3);
}
.feature-title {
  margin: 14px 0 0;
  font-size: 15px;
  font-weight: 600;
  color: #0f172a;
}
.feature-desc {
  margin: 8px 0 0;
  font-size: 12.5px;
  line-height: 1.75;
  color: #64748b;
  min-height: 66px;
}
.feature-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 6px;
  padding-top: 12px;
  border-top: 1px dashed #eef2f7;
}
.feature-status {
  font-size: 11.5px;
  padding: 2px 8px;
  border-radius: 999px;
}
.feature-status.ready {
  background: #ecfdf5;
  color: #059669;
}
.feature-status.locked {
  background: #fef2f2;
  color: #dc2626;
}
.feature-status.info {
  background: #f1f5f9;
  color: #64748b;
}
.feature-go {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: #2563eb;
}

/* 快捷提问 */
.quick {
  padding: 18px 20px;
  background: #fff;
  border-radius: 12px;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
}
.quick-head {
  display: flex;
  align-items: baseline;
  gap: 10px;
  margin-bottom: 12px;
}
.quick-title {
  font-size: 14px;
  font-weight: 600;
  color: #1e293b;
}
.quick-sub {
  font-size: 11.5px;
  color: #94a3b8;
}
.quick-list {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}
.quick-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 11px 12px;
  text-align: left;
  font-size: 12.5px;
  color: #334155;
  background: #f8fafc;
  border: 1px solid #eef2f7;
  border-radius: 9px;
  cursor: pointer;
  transition: all 0.15s ease;
}
.quick-item:hover {
  background: #eff6ff;
  border-color: #bfdbfe;
  color: #1d4ed8;
}
.quick-item .el-icon {
  color: #2563eb;
  flex-shrink: 0;
}

.portal-foot {
  margin-top: 8px;
  text-align: center;
  font-size: 11.5px;
  color: #cbd5e1;
}
.dialog-tip {
  margin: 14px 0 0;
  font-size: 12px;
  line-height: 1.7;
  color: #94a3b8;
}

@media (max-width: 1080px) {
  .feature-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .welcome {
    flex-direction: column;
  }
  .welcome-meta {
    padding-left: 0;
    padding-top: 18px;
    border-left: none;
    border-top: 1px solid rgba(148, 163, 184, 0.2);
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
}
@media (max-width: 760px) {
  .feature-grid,
  .quick-list {
    grid-template-columns: minmax(0, 1fr);
  }
  .welcome-meta {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .portal-header {
    padding: 0 14px;
  }
  .portal-body {
    padding: 16px 14px 32px;
  }
}
</style>
