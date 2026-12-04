<template>
  <aside class="sidebar" :class="{ 'is-collapsed': collapsed }">
    <div class="sidebar-logo">
      <div class="logo-mark">
        <el-icon :size="18"><Box /></el-icon>
      </div>
      <div v-show="!collapsed" class="logo-text">
        <span class="logo-title">智能仓储 WMS</span>
        <span class="logo-sub">Smart Warehouse</span>
      </div>
    </div>

    <el-scrollbar class="sidebar-scroll">
      <el-menu
        :default-active="activeMenu"
        :collapse="collapsed"
        :collapse-transition="false"
        unique-opened
        router
        class="sidebar-menu"
      >
        <SidebarItem
          v-for="item in visibleMenus"
          :key="`${item.path}-${item.name || ''}`"
          :item="item"
          base-path=""
        />
      </el-menu>
      <div v-if="!visibleMenus.length && !collapsed" class="menu-empty">
        <el-icon><InfoFilled /></el-icon>
        <span>当前账号暂无可访问菜单</span>
      </div>
    </el-scrollbar>

    <div class="sidebar-foot">
      <template v-if="!collapsed">
        <span class="foot-dot" />
        <span class="foot-text">服务在线 · 数据实时同步</span>
      </template>
      <el-tooltip v-else content="智能仓储 WMS v1.0" placement="right">
        <span class="foot-dot" />
      </el-tooltip>
    </div>
  </aside>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useAppStore } from '@/stores/app'
import { useUserStore } from '@/stores/user'
import SidebarItem from './SidebarItem.vue'

defineOptions({ name: 'AppSidebar' })

const route = useRoute()
const appStore = useAppStore()
const userStore = useUserStore()

const collapsed = computed(() => appStore.sidebarCollapsed)
const activeMenu = computed(() => route.meta?.activeMenu || route.path)
const visibleMenus = computed(() =>
  (userStore.menus || []).filter((menu) => menu && !menu.meta?.hidden)
)
</script>

<style scoped>
.sidebar {
  display: flex;
  flex-direction: column;
  width: 232px;
  height: 100vh;
  flex-shrink: 0;
  background: linear-gradient(180deg, #111827 0%, #0f172a 55%, #0b1220 100%);
  color: #cbd5e1;
  transition: width 0.2s ease;
  overflow: hidden;
}
.sidebar.is-collapsed {
  width: 64px;
}

.sidebar-logo {
  display: flex;
  align-items: center;
  gap: 10px;
  height: 56px;
  padding: 0 16px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.14);
  flex-shrink: 0;
  overflow: hidden;
}
.logo-mark {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  flex-shrink: 0;
  border-radius: 9px;
  background: linear-gradient(135deg, #2563eb, #1d4ed8);
  color: #fff;
  box-shadow: 0 2px 8px rgba(37, 99, 235, 0.45);
}
.logo-text {
  display: flex;
  flex-direction: column;
  line-height: 1.2;
  white-space: nowrap;
}
.logo-title {
  font-size: 14px;
  font-weight: 600;
  color: #f8fafc;
  letter-spacing: 0.5px;
}
.logo-sub {
  font-size: 10px;
  color: #64748b;
  letter-spacing: 1px;
  text-transform: uppercase;
}

.sidebar-scroll {
  flex: 1;
  min-height: 0;
  padding: 8px 0;
}
.sidebar-menu {
  border-right: none;
  background: transparent;
  --el-menu-bg-color: transparent;
  --el-menu-text-color: #cbd5e1;
  --el-menu-hover-bg-color: rgba(148, 163, 184, 0.12);
  --el-menu-active-color: #ffffff;
  --el-menu-item-height: 44px;
  --el-menu-sub-item-height: 40px;
}
.sidebar-menu:not(.el-menu--collapse) {
  width: 232px;
}
.sidebar-menu :deep(.el-menu-item),
.sidebar-menu :deep(.el-sub-menu__title) {
  margin: 2px 8px;
  border-radius: 8px;
  font-size: 13.5px;
}
.sidebar-menu :deep(.el-menu-item.is-active) {
  background: linear-gradient(90deg, #1d4ed8, #2563eb);
  color: #fff;
  box-shadow: 0 2px 10px rgba(37, 99, 235, 0.35);
}
.sidebar-menu :deep(.el-menu-item.is-active::before) {
  content: '';
  position: absolute;
  left: -8px;
  top: 50%;
  transform: translateY(-50%);
  width: 3px;
  height: 18px;
  border-radius: 0 3px 3px 0;
  background: #60a5fa;
}
.sidebar-menu :deep(.el-sub-menu .el-menu) {
  background: transparent;
}
.sidebar-menu :deep(.el-sub-menu .el-menu-item) {
  padding-left: 46px !important;
  font-size: 13px;
}
.sidebar-menu :deep(.el-icon) {
  font-size: 16px;
}
.sidebar-menu.el-menu--collapse :deep(.el-menu-item),
.sidebar-menu.el-menu--collapse :deep(.el-sub-menu__title) {
  margin: 2px 6px;
  padding-left: 0 !important;
  justify-content: center;
}
.sidebar-menu.el-menu--collapse :deep(.el-icon) {
  margin: 0;
}

.menu-empty {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 12px 18px;
  font-size: 12px;
  color: #64748b;
}

.sidebar-foot {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 40px;
  padding: 0 18px;
  border-top: 1px solid rgba(148, 163, 184, 0.14);
  flex-shrink: 0;
  white-space: nowrap;
}
.foot-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #22c55e;
  box-shadow: 0 0 6px rgba(34, 197, 94, 0.8);
  flex-shrink: 0;
}
.foot-text {
  font-size: 11px;
  color: #64748b;
}
</style>
