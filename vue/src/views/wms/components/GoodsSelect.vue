<template>
  <el-select
    :model-value="modelValue"
    :disabled="disabled"
    filterable
    remote
    clearable
    reserve-keyword
    :remote-method="remoteSearch"
    :loading="loading"
    :placeholder="placeholder"
    style="width: 100%"
    @update:model-value="onInput"
  >
    <el-option v-for="opt in options" :key="opt.id" :label="opt.label" :value="opt.id">
      <span class="text-gray-800">{{ opt.label }}</span>
    </el-option>
    <template #empty>
      <div class="py-2 text-center text-xs text-gray-400">输入关键字搜索商品</div>
    </template>
  </el-select>
</template>

<script setup>
/**
 * 商品远程搜索选择器
 * - v-model 绑定 goodsId
 * - 选中时 emit('change', 商品原始对象 | null)，调用方可取 unit/batchManaged/purchasePrice
 * - seed 用于编辑回显：{ id, label } 或 { id, goodsCode, goodsName }
 */
import { ref, watch, onMounted } from 'vue'
import { goodsApi } from '@/api/wms'

const props = defineProps({
  modelValue: { type: [Number, String], default: null },
  seed: { type: Object, default: null },
  placeholder: { type: String, default: '输入编码/名称搜索' },
  disabled: { type: Boolean, default: false }
})

const emit = defineEmits(['update:modelValue', 'change'])

const loading = ref(false)
const options = ref([])
const selectedOption = ref(null)

function seedOption() {
  const seed = props.seed
  if (!seed || !seed.id) return null
  const label = seed.label || [seed.goodsCode, seed.goodsName].filter(Boolean).join(' ')
  return { id: seed.id, label: label || `商品#${seed.id}` }
}

function ensureSeed() {
  const seeded = selectedOption.value || seedOption()
  if (!seeded) return
  if (!options.value.some((opt) => opt.id === seeded.id)) {
    options.value = [seeded, ...options.value]
  }
}

onMounted(ensureSeed)
watch(() => [props.seed?.id, props.seed?.label, props.seed?.goodsName], ensureSeed)

async function remoteSearch(keyword) {
  const kw = String(keyword || '').trim()
  if (!kw) {
    options.value = []
    ensureSeed()
    return
  }
  loading.value = true
  try {
    const data = await goodsApi.page({ pageNum: 1, pageSize: 50, keyword: kw, status: 1 })
    options.value = (data?.list || []).map((item) => ({
      id: item.id,
      label: `${item.goodsCode || ''} ${item.goodsName || ''}`.trim(),
      raw: item
    }))
    ensureSeed()
  } catch {
    options.value = []
    ensureSeed()
  } finally {
    loading.value = false
  }
}

function onInput(val) {
  const value = val === undefined ? null : val
  emit('update:modelValue', value)
  const hit = options.value.find((opt) => opt.id === value)
  if (hit) selectedOption.value = { id: hit.id, label: hit.label }
  if (value === null || value === undefined) selectedOption.value = null
  emit('change', hit?.raw || null)
}
</script>
