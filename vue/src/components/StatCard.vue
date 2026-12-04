<template>
  <div class="stat-card" :class="{ 'is-clickable': clickable }" @click="onClick">
    <div class="stat-icon" :style="{ background: softColor, color: color }">
      <el-icon :size="20"><component :is="icon" /></el-icon>
    </div>
    <div class="stat-body">
      <div class="stat-label">{{ label }}</div>
      <div class="stat-value">
        <span>{{ displayValue }}</span>
        <span v-if="unit" class="stat-unit">{{ unit }}</span>
      </div>
      <div v-if="hint" class="stat-hint">{{ hint }}</div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

defineOptions({ name: 'StatCard' })

const props = defineProps({
  label: { type: String, required: true },
  value: { type: [Number, String], default: null },
  unit: { type: String, default: '' },
  icon: { type: String, default: 'Box' },
  color: { type: String, default: '#2563eb' },
  hint: { type: String, default: '' },
  clickable: { type: Boolean, default: false }
})

const emit = defineEmits(['click'])

const displayValue = computed(() => {
  const v = props.value
  if (v === null || v === undefined || v === '') return '—'
  if (typeof v === 'number' && Number.isFinite(v)) {
    return v.toLocaleString('zh-CN', { maximumFractionDigits: 2 })
  }
  return v
})

/** #2563eb → rgba(37,99,235,.12) */
const softColor = computed(() => {
  const hex = props.color.replace('#', '')
  if (hex.length !== 6) return 'rgba(37, 99, 235, 0.12)'
  const r = parseInt(hex.slice(0, 2), 16)
  const g = parseInt(hex.slice(2, 4), 16)
  const b = parseInt(hex.slice(4, 6), 16)
  return `rgba(${r}, ${g}, ${b}, 0.12)`
})

function onClick() {
  if (props.clickable) emit('click')
}
</script>

<style scoped>
.stat-card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px 16px;
  background: #fff;
  border-radius: 10px;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
  border: 1px solid transparent;
  transition: box-shadow 0.18s ease, border-color 0.18s ease, transform 0.18s ease;
}
.stat-card.is-clickable {
  cursor: pointer;
}
.stat-card.is-clickable:hover {
  border-color: #dbeafe;
  box-shadow: 0 4px 14px rgba(15, 23, 42, 0.08);
  transform: translateY(-1px);
}
.stat-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 42px;
  height: 42px;
  border-radius: 10px;
  flex-shrink: 0;
}
.stat-body {
  min-width: 0;
  flex: 1;
}
.stat-label {
  font-size: 12.5px;
  color: #64748b;
  line-height: 1.4;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.stat-value {
  display: flex;
  align-items: baseline;
  gap: 4px;
  margin-top: 2px;
  font-size: 21px;
  font-weight: 600;
  color: #0f172a;
  line-height: 1.25;
  font-variant-numeric: tabular-nums;
}
.stat-unit {
  font-size: 12px;
  font-weight: 400;
  color: #94a3b8;
}
.stat-hint {
  margin-top: 2px;
  font-size: 11.5px;
  color: #94a3b8;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
</style>
