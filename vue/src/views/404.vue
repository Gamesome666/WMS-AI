<template>
  <div class="error-page">
    <div class="error-card">
      <div class="error-code">{{ code }}</div>
      <div class="error-title">{{ title }}</div>
      <p class="error-desc">{{ description }}</p>
      <div class="error-actions">
        <el-button type="primary" @click="goHome">返回首页</el-button>
        <el-button @click="goBack">返回上一页</el-button>
        <el-button v-if="code === 403" text type="primary" @click="logout">切换账号</el-button>
      </div>
      <p class="error-hint">
        {{ code === 403 ? '如需访问该页面，请联系管理员分配对应角色或权限点。' : '若为系统刚升级导致，请刷新页面重新加载路由。' }}
      </p>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { resolveLandingPath } from '@/router'
import { useUserStore } from '@/stores/user'

defineOptions({ name: 'NotFound' })

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

const code = computed(() => Number(route.meta?.code || 404))
const title = computed(() => (code.value === 403 ? '抱歉，你无权访问该页面' : '抱歉，页面走丢了'))
const description = computed(() =>
  code.value === 403
    ? '当前账号没有访问此页面的权限，或该功能未对你开放。'
    : '你访问的地址不存在，或者已被移动到其他菜单下。'
)

function goHome() {
  router.replace(resolveLandingPath(userStore) || '/')
}

function goBack() {
  if (window.history.length > 1) router.back()
  else goHome()
}

async function logout() {
  await userStore.logout()
  router.replace('/login')
}
</script>

<style scoped>
.error-page {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 100vh;
  padding: 24px;
  background: #f5f7fa;
}
.error-card {
  width: 100%;
  max-width: 520px;
  padding: 44px 36px 34px;
  background: #fff;
  border-radius: 16px;
  box-shadow: 0 12px 40px rgba(15, 23, 42, 0.08);
  text-align: center;
}
.error-code {
  font-size: 76px;
  font-weight: 700;
  line-height: 1;
  letter-spacing: 4px;
  background: linear-gradient(135deg, #1d4ed8, #38bdf8);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}
.error-title {
  margin-top: 16px;
  font-size: 18px;
  font-weight: 600;
  color: #0f172a;
}
.error-desc {
  margin: 10px auto 0;
  max-width: 380px;
  font-size: 13px;
  line-height: 1.7;
  color: #64748b;
}
.error-actions {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  margin-top: 24px;
  flex-wrap: wrap;
}
.error-hint {
  margin: 20px 0 0;
  font-size: 11.5px;
  color: #cbd5e1;
  line-height: 1.6;
}
</style>
