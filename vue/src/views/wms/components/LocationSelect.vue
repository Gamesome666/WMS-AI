<template>
  <el-select
    :model-value="modelValue"
    :disabled="disabled || !warehouseId"
    filterable
    clearable
    :loading="loading"
    :placeholder="warehouseId ? '请选择库位' : '请先选仓库'"
    style="width: 100%"
    @update:model-value="onInput"
  >
    <el-option v-for="opt in options" :key="opt.id" :label="opt.label" :value="opt.id" />
    <template #empty>
      <div class="py-2 text-center text-xs text-gray-400">该仓库暂无可用库位</div>
    </template>
  </el-select>
</template>

<script setup>
/**
 * 库位选择器（按仓库加载 GET /api/wms/location/options?warehouseId=）
 * - v-model 绑定 locationId
 * - seed 用于编辑回显：{ id, label }
 */
import { ref, watch, onMounted } from 'vue'
import { locationApi } from '@/api/wms'

const props = defineProps({
  modelValue: { type: [Number, String], default: null },
  warehouseId: { type: [Number, String], default: null },
  seed: { type: Object, default: null },
  disabled: { type: Boolean, default: false }
})

const emit = defineEmits(['update:modelValue'])

const loading = ref(false)
const options = ref([])

function toLabel(item) {
  const code = item.code || ''
  const label = item.label || ''
  if (code && label && !String(label).includes(code)) return `${code} ${label}`
  return label || code || `库位#${item.id}`
}

function seedOption() {
  const seed = props.seed
  if (!seed || !seed.id) return null
  return { id: seed.id, label: seed.label || `库位#${seed.id}` }
}

function ensureSeed() {
  const seeded = seedOption()
  if (!seeded) return
  if (!options.value.some((opt) => opt.id === seeded.id)) {
    options.value = [seeded, ...options.value]
  }
}

async function load() {
  if (!props.warehouseId) {
    options.value = []
    ensureSeed()
    return
  }
  loading.value = true
  try {
    const data = await locationApi.options(props.warehouseId)
    options.value = (data || []).map((item) => ({ id: item.id, label: toLabel(item) }))
    ensureSeed()
  } catch {
    options.value = []
    ensureSeed()
  } finally {
    loading.value = false
  }
}

onMounted(load)
watch(() => props.warehouseId, load)
watch(() => [props.seed?.id, props.seed?.label], ensureSeed)

function onInput(val) {
  emit('update:modelValue', val === undefined ? null : val)
}
</script>
