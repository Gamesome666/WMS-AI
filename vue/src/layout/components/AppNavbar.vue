<template>
  <header class="navbar">
    <div class="navbar-left">
      <button class="icon-btn" :title="collapsed ? '展开菜单' : '收起菜单'" @click="appStore.toggleSidebar()">
        <el-icon :size="18">
          <component :is="collapsed ? 'Expand' : 'Fold'" />
        </el-icon>
      </button>

      <el-breadcrumb separator="/" class="crumbs">
        <el-breadcrumb-item
          v-for="(crumb, index) in crumbs"
          :key="`${crumb.path}-${index}`"
          :to="index < crumbs.length - 1 ? { path: crumb.path } : undefined"
        >
          {{ crumb.title }}
        </el-breadcrumb-item>
      </el-breadcrumb>
    </div>

    <div class="navbar-right">
      <el-popover
        placement="bottom-end"
        :width="288"
        trigger="click"
        popper-class="todo-popper"
        @show="loadTodo"
      >
        <template #reference>
          <button class="icon-btn" title="待办单据">
            <el-badge :value="pendingCount" :max="99" :hidden="pendingCount === 0" type="danger">
              <el-icon :size="18"><Bell /></el-icon>
            </el-badge>
          </button>
        </template>
        <div class="todo-panel">
          <div class="todo-head">
            <span>待办单据</span>
            <span class="todo-total">共 {{ totalCount }} 项</span>
          </div>
          <div v-if="todoLoading" class="todo-loading">加载中…</div>
          <template v-else>
            <div
              v-for="row in todoRows"
              :key="row.key"
              class="todo-row"
              :class="{ 'is-empty': !row.value }"
              @click="goTodo(row)"
            >
              <span class="todo-dot" :style="{ background: row.color }" />
              <span class="todo-label">{{ row.label }}</span>
              <span class="todo-count" :class="{ zero: !row.value }">{{ row.value }}</span>
            </div>
          </template>
          <div class="todo-foot">数据来源：待办统计接口</div>
        </div>
      </el-popover>

      <el-dropdown trigger="click" @command="onUserCommand">
        <div class="user-chip">
          <el-avatar :size="30" class="user-avatar">{{ userStore.avatarText }}</el-avatar>
          <div class="user-meta">
            <span class="user-name">{{ userStore.displayName }}</span>
            <span class="user-role">{{ userStore.roleText }}</span>
          </div>
          <el-icon class="user-arrow"><ArrowDown /></el-icon>
        </div>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item command="profile">
              <el-icon><User /></el-icon>个人信息
            </el-dropdown-item>
            <el-dropdown-item command="password">
              <el-icon><Lock /></el-icon>修改密码
            </el-dropdown-item>
            <el-dropdown-item command="logout" divided>
              <el-icon><SwitchButton /></el-icon>退出登录
            </el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
    </div>

    <!-- 个人信息 -->
    <el-dialog v-model="profileVisible" title="个人信息" width="460px">
      <el-descriptions :column="1" border size="small">
        <el-descriptions-item label="用户名">{{ userStore.user?.username || '—' }}</el-descriptions-item>
        <el-descriptions-item label="昵称">{{ userStore.user?.nickname || '—' }}</el-descriptions-item>
        <el-descriptions-item label="部门">{{ userStore.user?.deptName || '—' }}</el-descriptions-item>
        <el-descriptions-item label="角色">{{ userStore.roleText }}</el-descriptions-item>
        <el-descriptions-item label="邮箱">{{ userStore.user?.email || '—' }}</el-descriptions-item>
        <el-descriptions-item label="手机">{{ userStore.user?.phone || '—' }}</el-descriptions-item>
        <el-descriptions-item label="权限点">{{ userStore.permissions.length }} 项</el-descriptions-item>
      </el-descriptions>
      <template #footer>
        <el-button @click="profileVisible = false">关闭</el-button>
      </template>
    </el-dialog>

    <!-- 修改密码 -->
    <el-dialog v-model="passwordVisible" title="修改密码" width="420px" @closed="resetPasswordForm">
      <el-form ref="passwordFormRef" :model="passwordForm" :rules="passwordRules" label-width="92px">
        <el-form-item label="原密码" prop="oldPassword">
          <el-input v-model="passwordForm.oldPassword" type="password" show-password placeholder="请输入原密码" />
        </el-form-item>
        <el-form-item label="新密码" prop="newPassword">
          <el-input v-model="passwordForm.newPassword" type="password" show-password placeholder="至少 6 位" />
        </el-form-item>
        <el-form-item label="确认密码" prop="confirmPassword">
          <el-input v-model="passwordForm.confirmPassword" type="password" show-password placeholder="再次输入新密码" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="passwordVisible = false">取消</el-button>
        <el-button type="primary" :loading="passwordSubmitting" @click="submitPassword">确定</el-button>
      </template>
    </el-dialog>
  </header>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getTodo } from '@/api/dashboard'
import { changePassword } from '@/api/auth'
import { useAppStore } from '@/stores/app'
import { useUserStore } from '@/stores/user'

defineOptions({ name: 'AppNavbar' })

const route = useRoute()
const router = useRouter()
const appStore = useAppStore()
const userStore = useUserStore()

const collapsed = computed(() => appStore.sidebarCollapsed)

/* ------------------------------ 面包屑 ------------------------------ */
const crumbs = computed(() => {
  const list = (route.matched || [])
    .filter((record) => record.meta?.title)
    .map((record) => ({ title: record.meta.title, path: record.path }))
  if (!list.length) list.push({ title: route.meta?.title || '控制台', path: route.path })
  return list
})

/* ------------------------------ 待办徽标 ------------------------------ */
const todo = ref(null)
const todoLoading = ref(false)

const TODO_META = [
  {
    key: 'pendingInbound',
    label: '待审核入库单',
    color: '#2563eb',
    components: ['wms/inbound/index'],
    paths: ['/order/inbound', '/wms/inbound/index']
  },
  {
    key: 'pendingOutbound',
    label: '待审核出库单',
    color: '#f59e0b',
    components: ['wms/outbound/index'],
    paths: ['/order/outbound', '/wms/outbound/index']
  },
  {
    key: 'adjustPending',
    label: '待审核调整单',
    color: '#8b5cf6',
    components: ['wms/adjust/index'],
    paths: ['/stock/adjust', '/wms/adjust/index']
  },
  {
    key: 'transferPending',
    label: '待审核移库单',
    color: '#0ea5e9',
    components: ['wms/transfer/index'],
    paths: ['/stock/transfer', '/wms/transfer/index']
  },
  {
    key: 'checkRunning',
    label: '盘点进行中',
    color: '#10b981',
    components: ['wms/check/index'],
    paths: ['/stock/check', '/wms/check/index']
  },
  {
    key: 'freezeActive',
    label: '冻结生效中',
    color: '#ef4444',
    components: ['wms/freeze/index'],
    paths: ['/stock/freeze', '/wms/freeze/index']
  }
]

const todoRows = computed(() =>
  TODO_META.map((item) => ({
    ...item,
    value: Number(todo.value?.[item.key] || 0)
  }))
)

const pendingCount = computed(() => {
  const data = todo.value || {}
  return Number(data.pendingInbound || 0) + Number(data.pendingOutbound || 0)
})

const totalCount = computed(() => todoRows.value.reduce((sum, row) => sum + row.value, 0))

async function loadTodo() {
  todoLoading.value = true
  try {
    const data = await getTodo()
    todo.value = data && typeof data === 'object' ? data : null
  } catch (e) {
    // 徽标为辅助信息，失败时静默降级，不打断主流程
    todo.value = null
  } finally {
    todoLoading.value = false
  }
}

/** 在已注册路由里找真实路径，找不到就提示，避免跳到 404 */
function resolvePath(candidates) {
  const routes = router.getRoutes()
  for (const candidate of candidates || []) {
    const hit = routes.find((record) => record.path === candidate)
    if (hit) return hit.path
  }
  return ''
}

/** 优先用后端菜单里 component 对应的真实路径 */
function pickTarget(components, paths) {
  const byMenu = userStore.findMenuPath(components)
  if (byMenu && router.getRoutes().some((record) => record.path === byMenu)) return byMenu
  return resolvePath(paths)
}

function goTodo(row) {
  const target = pickTarget(row.components, row.paths)
  if (!target) {
    ElMessage.info(`「${row.label}」模块暂未开放`)
    return
  }
  router.push(target)
}

onMounted(loadTodo)

/* ------------------------------ 用户操作 ------------------------------ */
const profileVisible = ref(false)
const passwordVisible = ref(false)
const passwordSubmitting = ref(false)
const passwordFormRef = ref(null)
const passwordForm = reactive({ oldPassword: '', newPassword: '', confirmPassword: '' })

const passwordRules = {
  oldPassword: [{ required: true, message: '请输入原密码', trigger: 'blur' }],
  newPassword: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { min: 6, max: 32, message: '密码长度 6 ~ 32 位', trigger: 'blur' }
  ],
  confirmPassword: [
    { required: true, message: '请再次输入新密码', trigger: 'blur' },
    {
      validator: (rule, value, callback) => {
        if (value !== passwordForm.newPassword) callback(new Error('两次输入的密码不一致'))
        else callback()
      },
      trigger: 'blur'
    }
  ]
}

function resetPasswordForm() {
  passwordForm.oldPassword = ''
  passwordForm.newPassword = ''
  passwordForm.confirmPassword = ''
  passwordFormRef.value?.clearValidate()
}

async function onUserCommand(command) {
  if (command === 'profile') {
    profileVisible.value = true
    return
  }
  if (command === 'password') {
    passwordVisible.value = true
    return
  }
  if (command === 'logout') {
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
}

async function submitPassword() {
  if (!passwordFormRef.value) return
  try {
    await passwordFormRef.value.validate()
  } catch (e) {
    return
  }
  passwordSubmitting.value = true
  try {
    await changePassword({
      oldPassword: passwordForm.oldPassword,
      newPassword: passwordForm.newPassword
    })
    passwordVisible.value = false
    ElMessage.success('密码已修改，请重新登录')
    await userStore.logout()
    router.replace('/login')
  } catch (e) {
    // 错误提示由 request 层统一处理
  } finally {
    passwordSubmitting.value = false
  }
}
</script>

<style scoped>
.navbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  height: 56px;
  padding: 0 16px 0 8px;
  background: #fff;
  border-bottom: 1px solid #e8edf3;
  flex-shrink: 0;
  gap: 12px;
}
.navbar-left {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}
.icon-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  border: none;
  border-radius: 8px;
  background: transparent;
  color: #475569;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease;
}
.icon-btn:hover {
  background: #f1f5f9;
  color: #2563eb;
}
.crumbs {
  font-size: 13px;
  white-space: nowrap;
  overflow: hidden;
}
.crumbs :deep(.el-breadcrumb__inner) {
  color: #94a3b8;
  font-weight: 400;
}
.crumbs :deep(.el-breadcrumb__item:last-child .el-breadcrumb__inner) {
  color: #1e293b;
  font-weight: 500;
}
.navbar-right {
  display: flex;
  align-items: center;
  gap: 4px;
}
.user-chip {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 38px;
  padding: 0 8px;
  border-radius: 8px;
  cursor: pointer;
  transition: background 0.15s ease;
}
.user-chip:hover {
  background: #f1f5f9;
}
.user-avatar {
  background: linear-gradient(135deg, #2563eb, #1d4ed8);
  color: #fff;
  font-size: 13px;
  font-weight: 600;
}
.user-meta {
  display: flex;
  flex-direction: column;
  line-height: 1.25;
  max-width: 120px;
}
.user-name {
  font-size: 13px;
  font-weight: 500;
  color: #1e293b;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.user-role {
  font-size: 11px;
  color: #94a3b8;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.user-arrow {
  color: #94a3b8;
  font-size: 12px;
}

.todo-panel {
  margin: -4px;
}
.todo-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 4px 4px 8px;
  font-size: 13px;
  font-weight: 600;
  color: #1e293b;
  border-bottom: 1px solid #eef2f7;
}
.todo-total {
  font-size: 11.5px;
  font-weight: 400;
  color: #94a3b8;
}
.todo-loading {
  padding: 14px 4px;
  font-size: 12.5px;
  color: #94a3b8;
  text-align: center;
}
.todo-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 6px;
  border-radius: 6px;
  font-size: 12.5px;
  color: #334155;
  cursor: pointer;
  transition: background 0.15s ease;
}
.todo-row:hover {
  background: #f1f5f9;
}
.todo-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  flex-shrink: 0;
}
.todo-label {
  flex: 1;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.todo-count {
  font-weight: 600;
  color: #dc2626;
  font-variant-numeric: tabular-nums;
}
.todo-count.zero {
  color: #cbd5e1;
}
.todo-foot {
  margin-top: 6px;
  padding: 6px 4px 0;
  border-top: 1px solid #eef2f7;
  font-size: 11px;
  color: #cbd5e1;
}
</style>
