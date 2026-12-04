<template>
  <div class="admin-layout">
    <AppSidebar />
    <div class="admin-body">
      <AppNavbar />
      <main class="admin-main">
        <router-view v-slot="{ Component, route: current }">
          <transition name="page-fade" mode="out-in">
            <component :is="Component" :key="current.fullPath" />
          </transition>
        </router-view>
      </main>
    </div>
  </div>
</template>

<script setup>
import AppNavbar from './components/AppNavbar.vue'
import AppSidebar from './components/AppSidebar.vue'

defineOptions({ name: 'AdminLayout' })
</script>

<style scoped>
.admin-layout {
  display: flex;
  height: 100vh;
  overflow: hidden;
  background: #f5f7fa;
}
.admin-body {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-width: 0;
  height: 100vh;
}
.admin-main {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  overflow-x: hidden;
  /* 底部多留 64px：让 AI 浮动助手（右下角 56px 悬浮球）不压住页面最后一行内容 */
  padding: 16px 16px 72px;
  scroll-behavior: smooth;
}
.page-fade-enter-active,
.page-fade-leave-active {
  transition: opacity 0.16s ease, transform 0.16s ease;
}
.page-fade-enter-from {
  opacity: 0;
  transform: translateY(6px);
}
.page-fade-leave-to {
  opacity: 0;
}
</style>
