<template>
  <div class="page-container">
    <!-- 搜索区 -->
    <div class="wms-card p-4">
      <el-form :inline="true" :model="query" @submit.prevent>
        <el-form-item label="关键字">
          <el-input
            v-model="query.keyword"
            placeholder="库位/商品编码/名称/批次"
            clearable
            style="width: 180px"
            @keyup.enter="handleSearch"
          />
        </el-form-item>
        <el-form-item label="仓库">
          <el-select
            v-model="query.warehouseId"
            placeholder="全部仓库"
            clearable
            filterable
            style="width: 160px"
            @change="handleWarehouseChange"
          >
            <el-option v-for="w in warehouses" :key="w.id" :label="`${w.warehouseCode} ${w.warehouseName}`" :value="w.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="库区">
          <el-select v-model="query.areaId" placeholder="全部库区" clearable filterable style="width: 150px">
            <el-option v-for="a in areas" :key="a.id" :label="`${a.areaCode} ${a.areaName}`" :value="a.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="库位">
          <div style="width: 170px">
            <LocationSelect v-model="query.locationId" :warehouse-id="query.warehouseId" />
          </div>
        </el-form-item>
        <el-form-item label="商品">
          <div style="width: 200px">
            <GoodsSelect v-model="query.goodsId" :seed="goodsSeed" placeholder="输入编码/名称" />
          </div>
        </el-form-item>
        <el-form-item label="批次号">
          <el-input v-model="query.batchNo" placeholder="批次号" clearable style="width: 140px" @keyup.enter="handleSearch" />
        </el-form-item>
        <el-form-item label="临期">
          <el-select v-model="query.expiringDays" placeholder="不限" clearable style="width: 150px">
            <el-option v-for="opt in EXPIRING_OPTIONS" :key="opt.value" :label="opt.label" :value="opt.value" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :icon="Search" @click="handleSearch">查询</el-button>
          <el-button :icon="Refresh" @click="handleReset">重置</el-button>
        </el-form-item>
        <el-form-item class="ml-auto">
          <el-button type="success" plain :icon="Download" :loading="exporting" @click="handleExport">导出 CSV</el-button>
        </el-form-item>
      </el-form>
    </div>

    <!-- 表格区 -->
    <div class="wms-card p-4 mt-3">
      <el-table v-loading="loading" :data="list" border stripe row-key="id" class="w-full" show-summary :summary-method="summaryMethod">
        <el-table-column prop="warehouseName" label="仓库" min-width="110" show-overflow-tooltip>
          <template #default="{ row }">{{ dash(row.warehouseName) }}</template>
        </el-table-column>
        <el-table-column prop="areaName" label="库区" min-width="130" show-overflow-tooltip>
          <template #default="{ row }">{{ dash(row.areaName) }}</template>
        </el-table-column>
        <el-table-column prop="locationCode" label="库位" width="120">
          <template #default="{ row }">
            <span class="mono">{{ dash(row.locationCode) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="goodsCode" label="商品编码" width="130">
          <template #default="{ row }">
            <span class="mono">{{ dash(row.goodsCode) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="goodsName" label="商品名称" min-width="180" show-overflow-tooltip>
          <template #default="{ row }">{{ dash(row.goodsName) }}</template>
        </el-table-column>
        <el-table-column prop="unit" label="单位" width="70" align="center">
          <template #default="{ row }">{{ dash(row.unit) }}</template>
        </el-table-column>
        <el-table-column prop="batchNo" label="批次号" width="130">
          <template #default="{ row }">
            <span class="mono">{{ dash(row.batchNo) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="在库量" width="110" align="right">
          <template #default="{ row }">{{ fmtQty(row.quantity) }}</template>
        </el-table-column>
        <el-table-column label="冻结量" width="100" align="right">
          <template #default="{ row }">{{ fmtQty(row.frozenQty) }}</template>
        </el-table-column>
        <el-table-column label="可用量" width="110" align="right">
          <template #default="{ row }">
            <span :class="availableOf(row) <= 0 ? 'text-red-600 font-medium' : 'text-green-600 font-medium'">
              {{ fmtQty(availableOf(row)) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="到期日" width="120" align="center">
          <template #default="{ row }">{{ dash(row.expiryDate) }}</template>
        </el-table-column>
        <el-table-column label="更新时间" width="170" align="center">
          <template #default="{ row }">{{ dash(row.updateTime || row.lastInTime) }}</template>
        </el-table-column>
        <template #empty>
          <el-empty description="暂无库存数据" :image-size="90" />
        </template>
      </el-table>

      <div class="flex justify-end mt-3">
        <el-pagination
          v-model:current-page="query.pageNum"
          v-model:page-size="query.pageSize"
          :page-sizes="[10, 20, 50]"
          :total="total"
          background
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="handleSizeChange"
          @current-change="loadList"
        />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Search, Refresh, Download } from '@element-plus/icons-vue'
import { goodsApi, stockApi, warehouseApi } from '@/api/wms'
import GoodsSelect from '@/views/wms/components/GoodsSelect.vue'
import LocationSelect from '@/views/wms/components/LocationSelect.vue'
import {
  EXPIRING_OPTIONS,
  cleanParams,
  dash,
  downloadText,
  fetchAreaOptions,
  fmtQty,
  num,
  pickDeepLink,
  queryId,
  queryText,
  toCsv,
  todayStamp
} from '@/views/wms/components/common'

/**
 * AI 浮窗 / 外部链接跳进来的 query（契约）：
 * /stock/list?keyword=&goodsId=&warehouseId=
 */
const DEEP_LINK_SPEC = {
  keyword: queryText,
  goodsId: queryId,
  warehouseId: queryId
}

const route = useRoute()

const loading = ref(false)
const exporting = ref(false)
const list = ref([])
const total = ref(0)
const warehouses = ref([])
const areas = ref([])
/** 深链 goodsId 的回显种子：{ id, label }，传给 GoodsSelect 显示商品名 */
const goodsSeed = ref(null)
const query = reactive({
  pageNum: 1,
  pageSize: 10,
  keyword: '',
  warehouseId: null,
  areaId: null,
  locationId: null,
  goodsId: null,
  batchNo: '',
  expiringDays: null
})

function availableOf(row) {
  if (row.availableQty !== null && row.availableQty !== undefined) return num(row.availableQty)
  return num(row.quantity) - num(row.frozenQty)
}

async function loadList() {
  loading.value = true
  try {
    const data = await stockApi.page(cleanParams(query))
    list.value = data?.list || []
    total.value = data?.total || 0
  } catch {
    // request 层已提示
  } finally {
    loading.value = false
  }
}

async function loadWarehouses() {
  try {
    warehouses.value = (await warehouseApi.list()) || []
  } catch {
    warehouses.value = []
  }
}

async function loadAreas(warehouseId) {
  areas.value = []
  if (!warehouseId) return
  try {
    areas.value = await fetchAreaOptions(warehouseId)
  } catch {
    areas.value = []
  }
}

async function handleWarehouseChange(warehouseId) {
  query.areaId = null
  query.locationId = null
  await loadAreas(warehouseId)
}

/** 深链 goodsId 回显：拉一次商品详情，把「G10001 65W 氮化镓充电器」塞进下拉 */
async function loadGoodsSeed(goodsId) {
  try {
    const data = await goodsApi.detail(goodsId)
    const item = data?.goods || data || {}
    const id = item.id ?? goodsId
    const label = [item.goodsCode, item.goodsName].filter(Boolean).join(' ')
    goodsSeed.value = { id, label: label || `商品#${id}` }
  } catch {
    goodsSeed.value = { id: goodsId, label: `商品#${goodsId}` }
  }
}

function handleSearch() {
  query.pageNum = 1
  loadList()
}

function handleReset() {
  query.keyword = ''
  query.warehouseId = null
  query.areaId = null
  query.locationId = null
  query.goodsId = null
  query.batchNo = ''
  query.expiringDays = null
  areas.value = []
  goodsSeed.value = null
  query.pageNum = 1
  loadList()
}

function handleSizeChange() {
  query.pageNum = 1
  loadList()
}

function summaryMethod({ columns, data }) {
  return columns.map((column, index) => {
    if (index === 0) return '本页合计'
    if (['在库量', '冻结量', '可用量'].includes(column.label)) {
      const key = column.label === '在库量' ? 'quantity' : column.label === '冻结量' ? 'frozenQty' : 'availableQty'
      const sum = data.reduce((acc, row) => acc + (key === 'availableQty' ? availableOf(row) : num(row[key])), 0)
      return fmtQty(sum)
    }
    return ''
  })
}

/* ------------------------------------------------------------ 导出 CSV */
// 后端 PageQuery 的 pageSize 上限为 500（实测 5000 被截到 500），因此按 500/页循环取全量
const EXPORT_PAGE_SIZE = 500
const EXPORT_MAX_PAGES = 20 // 兜底：最多 10000 行，避免异常 total 造成长时间循环

const CSV_COLUMNS = [
  { label: '仓库', key: 'warehouseName' },
  { label: '库区', key: 'areaName' },
  { label: '库位', key: 'locationCode' },
  { label: '商品编码', key: 'goodsCode' },
  { label: '商品名称', key: 'goodsName' },
  { label: '单位', key: 'unit' },
  { label: '批次号', key: 'batchNo' },
  { label: '在库量', key: 'quantity', fmt: (row) => num(row.quantity).toFixed(2) },
  { label: '冻结量', key: 'frozenQty', fmt: (row) => num(row.frozenQty).toFixed(2) },
  { label: '可用量', fmt: (row) => availableOf(row).toFixed(2) },
  { label: '到期日', fmt: (row) => row.expiryDate || '' },
  { label: '更新时间', fmt: (row) => row.updateTime || row.lastInTime || '' }
]

async function fetchAllForExport() {
  const params = cleanParams(query)
  const first = await stockApi.page({ ...params, pageNum: 1, pageSize: EXPORT_PAGE_SIZE })
  const total = num(first?.total)
  const rows = [...(first?.list || [])]
  const pages = Math.min(Math.ceil(total / EXPORT_PAGE_SIZE), EXPORT_MAX_PAGES)
  for (let page = 2; page <= pages; page += 1) {
    const data = await stockApi.page({ ...params, pageNum: page, pageSize: EXPORT_PAGE_SIZE })
    const list = data?.list || []
    if (!list.length) break
    rows.push(...list)
  }
  return { rows, total }
}

async function handleExport() {
  exporting.value = true
  try {
    const { rows, total } = await fetchAllForExport()
    if (!rows.length) {
      ElMessage.warning('当前筛选条件下没有可导出的数据')
      return
    }
    const csv = toCsv(CSV_COLUMNS, rows)
    downloadText(`库存明细_${todayStamp()}.csv`, csv)
    if (total > rows.length) {
      ElMessage.success(`已导出 ${rows.length} 条（共 ${total} 条，单次上限 ${EXPORT_PAGE_SIZE * EXPORT_MAX_PAGES}）`)
    } else {
      ElMessage.success(`已导出 ${rows.length} 条库存明细`)
    }
  } catch {
    // request 层已提示
  } finally {
    exporting.value = false
  }
}

/* ------------------------------------------------------- AI 深链跳转 */
/**
 * 把 query 预填到筛选表单并只查一次（onMounted 一次，不 watch route.query）。
 * URL 上的 query 保留不清洗：layout 用 :key="fullPath" 重建页面，清 query 会二次挂载丢状态。
 */
async function applyDeepLink(deep) {
  if (deep.keyword) query.keyword = deep.keyword
  if (deep.warehouseId !== undefined) {
    query.warehouseId = deep.warehouseId
    // 仓库选中后要带出库区下拉，否则表单里是空的、看不出筛选范围
    await loadAreas(deep.warehouseId)
  }
  if (deep.goodsId !== undefined) {
    query.goodsId = deep.goodsId
    await loadGoodsSeed(deep.goodsId)
  }
}

onMounted(async () => {
  const deep = pickDeepLink(route.query, DEEP_LINK_SPEC)
  if (Object.keys(deep).length) await applyDeepLink(deep)
  await Promise.all([loadWarehouses(), loadList()])
})
</script>

<style scoped>
.mono {
  font-family: Consolas, Monaco, 'Courier New', monospace;
}
</style>
