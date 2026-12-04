<template>
  <div class="empty-state" :style="{ padding: compact ? '24px 12px' : '48px 16px' }">
    <el-icon class="empty-icon" :size="compact ? 26 : 34"><component :is="icon" /></el-icon>
    <div class="empty-title">{{ title }}</div>
    <p v-if="description" class="empty-desc">{{ description }}</p>
    <div v-if="$slots.default" class="empty-actions">
      <slot />
    </div>
  </div>
</template>

<script setup>
defineOptions({ name: 'EmptyState' })

defineProps({
  icon: { type: String, default: 'Box' },
  title: { type: String, default: '暂无数据' },
  description: { type: String, default: '' },
  compact: { type: Boolean, default: false }
})
</script>

<style scoped>
.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  color: #94a3b8;
}
.empty-icon {
  color: #cbd5e1;
}
.empty-title {
  margin-top: 10px;
  font-size: 14px;
  font-weight: 500;
  color: #64748b;
}
.empty-desc {
  margin: 6px 0 0;
  font-size: 12.5px;
  color: #94a3b8;
  max-width: 420px;
  line-height: 1.6;
}
.empty-actions {
  margin-top: 14px;
  display: flex;
  align-items: center;
  gap: 8px;
}
</style>
