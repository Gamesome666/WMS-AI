<template>
  <div v-if="list.length" class="reference-chips">
    <span class="chips-label">
      <el-icon><Link /></el-icon>
      <span>相关数据</span>
    </span>
    <button
      v-for="(item, index) in list"
      :key="`${item.path}-${index}`"
      type="button"
      class="ref-chip"
      :class="`type-${chipType(item)}`"
      :title="`${item.label}（${item.path}）`"
      :data-path="item.path"
      :data-query="JSON.stringify(item.query || {})"
      @click="open(item)"
    >
      <el-icon class="chip-icon"><component :is="iconOf(item)" /></el-icon>
      <span class="chip-text">{{ item.label }}</span>
      <el-icon class="chip-arrow"><ArrowRight /></el-icon>
    </button>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useRouter } from 'vue-router'

const props = defineProps({
  /** [{ type, label, path, query }]，空数组时不渲染 */
  items: { type: Array, default: () => [] }
})

const emit = defineEmits(['navigate'])
const router = useRouter()

const list = computed(() =>
  (Array.isArray(props.items) ? props.items : []).filter(
    (item) => item && typeof item.path === 'string' && item.path.startsWith('/')
  )
)

/** 图标按契约 type 区分（docs/04-接口契约.md 10.2） */
const ICON_MAP = {
  goods: 'Goods',
  stock: 'Box',
  inbound: 'Download',
  outbound: 'Upload',
  'alert-low': 'Warning',
  'alert-over': 'WarningFilled',
  'alert-expiring': 'AlarmClock',
  alert: 'Bell',
  warehouse: 'OfficeBuilding',
  location: 'Location',
  order: 'Document',
  board: 'DataBoard',
  dashboard: 'DataBoard'
}

const COLOR_MAP = {
  goods: 'goods',
  stock: 'stock',
  inbound: 'inbound',
  outbound: 'outbound',
  'alert-low': 'alert-low',
  'alert-over': 'alert-over',
  'alert-expiring': 'alert-expiring',
  alert: 'alert-low',
  warehouse: 'stock',
  location: 'stock',
  order: 'inbound',
  board: 'stats',
  dashboard: 'stats'
}

function chipType(item) {
  return COLOR_MAP[item?.type] || 'default'
}

function iconOf(item) {
  return ICON_MAP[item?.type] || 'Link'
}

/** 跳转参数形状严格按契约：{ path, query } */
function open(item) {
  if (!item || !item.path) return
  router.push({ path: item.path, query: item.query || {} })
  emit('navigate', item)
}
</script>

<style scoped>
.reference-chips {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}
.chips-label {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11px;
  color: #94a3b8;
  flex-shrink: 0;
}
.ref-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  max-width: 100%;
  padding: 4px 8px 4px 7px;
  font-size: 12px;
  line-height: 1.5;
  color: #1d4ed8;
  background: #eff6ff;
  border: 1px solid #dbeafe;
  border-radius: 999px;
  cursor: pointer;
  transition: background 0.15s ease, border-color 0.15s ease, transform 0.15s ease;
}
.ref-chip:hover {
  background: #dbeafe;
  border-color: #bfdbfe;
  transform: translateY(-1px);
}
.ref-chip:active {
  transform: translateY(0);
}
.chip-icon {
  font-size: 12px;
  flex-shrink: 0;
}
.chip-text {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 220px;
}
.chip-arrow {
  font-size: 10px;
  opacity: 0.55;
  flex-shrink: 0;
}
.ref-chip:hover .chip-arrow {
  opacity: 1;
}

/* 类型配色 */
.ref-chip.type-stock {
  color: #4338ca;
  background: #eef2ff;
  border-color: #e0e7ff;
}
.ref-chip.type-stock:hover {
  background: #e0e7ff;
}
.ref-chip.type-inbound {
  color: #047857;
  background: #ecfdf5;
  border-color: #d1fae5;
}
.ref-chip.type-inbound:hover {
  background: #d1fae5;
}
.ref-chip.type-outbound {
  color: #b45309;
  background: #fffbeb;
  border-color: #fef3c7;
}
.ref-chip.type-outbound:hover {
  background: #fef3c7;
}
.ref-chip.type-alert-low {
  color: #b91c1c;
  background: #fef2f2;
  border-color: #fee2e2;
}
.ref-chip.type-alert-low:hover {
  background: #fee2e2;
}
.ref-chip.type-alert-over {
  color: #c2410c;
  background: #fff7ed;
  border-color: #ffedd5;
}
.ref-chip.type-alert-over:hover {
  background: #ffedd5;
}
.ref-chip.type-alert-expiring {
  color: #6d28d9;
  background: #f5f3ff;
  border-color: #ede9fe;
}
.ref-chip.type-alert-expiring:hover {
  background: #ede9fe;
}
.ref-chip.type-stats {
  color: #0e7490;
  background: #ecfeff;
  border-color: #cffafe;
}
.ref-chip.type-stats:hover {
  background: #cffafe;
}
.ref-chip.type-default {
  color: #475569;
  background: #f8fafc;
  border-color: #e2e8f0;
}
.ref-chip.type-default:hover {
  background: #f1f5f9;
}
</style>
