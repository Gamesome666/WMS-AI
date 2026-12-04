<template>
  <router-view />
  <!-- 全局浮动助手：登录后常驻右下角，登录页 / 整页聊天页 / 404 自动隐藏 -->
  <AgentFloat />
</template>

<script setup>
import AgentFloat from '@/components/agent/AgentFloat.vue'
</script>
