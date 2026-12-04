<template>
  <div class="page-container">
    <!-- 搜索区 -->
    <div class="wms-card p-4">
      <el-form :inline="true" :model="query" @submit.prevent>
        <el-form-item label="业务类型">
          <el-select v-model="query.bizType" placeholder="全部" clearable style="width: 130px">
            <el-option v-for="t in BIZ_TYPES" :key="t.value" :label="t.label" :value="t.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="仓库">
          <el-select v-model="query.warehouseId" placeholder="全部仓库" clearable filterable style="width: 160px">
            <el-option v-for="w in warehouses" :key="w.id" :label="`${w.warehouseCode} ${w.warehouseName}`" :value="w.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="商品">
          <div style="width: 200px">
            <GoodsSelect v-model="query.goodsId" placeholder="输入编码/名称" />
          </div>
        </el-form-item>
        <el-form-item label="时间范围">
          <el-date-picker
            v-model="timeRange"
            type="datetimerange"
            value-format="YYYY-MM-DD HH:mm:ss"
            :default-time="defaultTime"
            start-placeholder="开始时间"
            end-placeholder="结束时间"
            style="width: 340px"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :icon="Search" @click="handleSearch">查询</el-button>
          <el-button :icon="Refresh" @click="handleReset">重置</el-button>
        </el-form-item>
      </el-form>
    </div>

    <!-- 表格区 -->
    <div class="wms-card p-4 mt-3">
      <el-table v-loading="loading" :data="list" border stripe row-key="id" class="w-full">
        <el-table-column label="业务类型" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="dictType(BIZ_TYPES, row.bizType)" effect="light" size="small">
              {{ dictLabel(BIZ_TYPES, row.bizType) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="bizOrderNo" label="来源单号" width="170">
          <template #default="{ row }">
            <span class="mono">{{ dash(row.bizOrderNo) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="warehouseName" label="仓库" min-width="110" show-overflow-tooltip>
          <template #default="{ row }">{{ dash(row.warehouseName) }}</template>
        </el-table-column>
        <el-table-column prop="locationCode" label="库位" width="120">
          <template #default="{ row }">
            <span class="mono">{{ dash(row.locationCode) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="goodsName" label="商品" min-width="180" show-overflow-tooltip>
          <template #default="{ row }">{{ dash(row.goodsName) }}</template>
        </el-table-column>
        <el-table-column prop="batchNo" label="批次号" width="130">
          <template #default="{ row }">
            <span class="mono">{{ dash(row.batchNo) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="变动数量" width="110" align="right">
          <template #default="{ row }">
            <span :class="num(row.changeQty) >= 0 ? 'text-green-600 font-medium' : 'text-red-600 font-medium'">
              {{ num(row.changeQty) > 0 ? '+' : '' }}{{ fmtQty(row.changeQty) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="变动前" width="100" align="right">
          <template #default="{ row }">{{ fmtQty(row.beforeQty) }}</template>
        </el-table-column>
        <el-table-column label="变动后" width="100" align="right">
          <template #default="{ row }">{{ fmtQty(row.afterQty) }}</template>
        </el-table-column>
        <el-table-column prop="operator" label="操作人" width="110">
          <template #default="{ row }">{{ dash(row.operator) }}</template>
        </el-table-column>
        <el-table-column prop="remark" label="备注" min-width="160" show-overflow-tooltip>
          <template #default="{ row }">{{ dash(row.remark) }}</template>
        </el-table-column>
        <el-table-column prop="createTime" label="操作时间" width="170" align="center">
          <template #default="{ row }">{{ dash(row.createTime) }}</template>
        </el-table-column>
        <template #empty>
          <el-empty description="暂无库存流水" :image-size="90" />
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
import { Search, Refresh } from '@element-plus/icons-vue'
import { stockApi, warehouseApi } from '@/api/wms'
import GoodsSelect from '@/views/wms/components/GoodsSelect.vue'
import { BIZ_TYPES, cleanParams, dash, dictLabel, dictType, fmtQty, num } from '@/views/wms/components/common'

const loading = ref(false)
const list = ref([])
const total = ref(0)
const warehouses = ref([])
const timeRange = ref([])
const defaultTime = [new Date(2000, 0, 1, 0, 0, 0), new Date(2000, 0, 1, 23, 59, 59)]
const query = reactive({ pageNum: 1, pageSize: 10, bizType: '', warehouseId: null, goodsId: null })

async function loadList() {
  loading.value = true
  try {
    const params = cleanParams(query)
    if (timeRange.value && timeRange.value.length === 2) {
      params.beginTime = timeRange.value[0]
      params.endTime = timeRange.value[1]
    }
    const data = await stockApi.flowPage(params)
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

function handleSearch() {
  query.pageNum = 1
  loadList()
}

function handleReset() {
  query.bizType = ''
  query.warehouseId = null
  query.goodsId = null
  timeRange.value = []
  query.pageNum = 1
  loadList()
}

function handleSizeChange() {
  query.pageNum = 1
  loadList()
}

onMounted(() => {
  Promise.all([loadWarehouses(), loadList()])
})
</script>

<style scoped>
.mono {
  font-family: Consolas, Monaco, 'Courier New', monospace;
}
</style>
