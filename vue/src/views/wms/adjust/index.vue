<template>
  <div class="page-container">
    <!-- 搜索区 -->
    <div class="wms-card p-4">
      <el-form :inline="true" :model="query" @submit.prevent>
        <el-form-item label="单号">
          <el-input v-model="query.orderNo" placeholder="调整单号" clearable style="width: 170px" @keyup.enter="handleSearch" />
        </el-form-item>
        <el-form-item label="仓库">
          <el-select v-model="query.warehouseId" placeholder="全部仓库" clearable filterable style="width: 170px">
            <el-option v-for="w in warehouses" :key="w.id" :label="`${w.warehouseCode} ${w.warehouseName}`" :value="w.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="调整类型">
          <el-select v-model="query.adjustType" placeholder="全部" clearable style="width: 120px">
            <el-option v-for="t in ADJUST_TYPES" :key="t.value" :label="t.label" :value="t.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="query.status" placeholder="全部" clearable style="width: 120px">
            <el-option label="草稿" :value="0" />
            <el-option label="待审核" :value="1" />
            <el-option label="已调整" :value="2" />
            <el-option label="已作废" :value="3" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :icon="Search" @click="handleSearch">查询</el-button>
          <el-button :icon="Refresh" @click="handleReset">重置</el-button>
        </el-form-item>
        <el-form-item class="ml-auto">
          <el-button type="primary" :icon="Plus" @click="openCreate">新增调整单</el-button>
        </el-form-item>
      </el-form>
    </div>

    <!-- 表格区 -->
    <div class="wms-card p-4 mt-3">
      <el-table v-loading="loading" :data="list" border stripe row-key="id" class="w-full">
        <el-table-column prop="orderNo" label="调整单号" width="170">
          <template #default="{ row }">
            <span class="mono">{{ row.orderNo }}</span>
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
        <el-table-column label="调整类型" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="dictType(ADJUST_TYPES, row.adjustType)" effect="light" size="small">
              {{ dictLabel(ADJUST_TYPES, row.adjustType) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="调整前" width="100" align="right">
          <template #default="{ row }">{{ fmtQty(row.beforeQty) }}</template>
        </el-table-column>
        <el-table-column label="调整数量" width="110" align="right">
          <template #default="{ row }">
            <span :class="row.adjustType === 'profit' ? 'text-green-600' : 'text-red-600'">
              {{ row.adjustType === 'profit' ? '+' : '-' }}{{ fmtQty(row.adjustQty) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="调整后" width="100" align="right">
          <template #default="{ row }">{{ fmtQty(row.afterQty) }}</template>
        </el-table-column>
        <el-table-column prop="reason" label="原因" min-width="160" show-overflow-tooltip>
          <template #default="{ row }">{{ dash(row.reason) }}</template>
        </el-table-column>
        <el-table-column label="状态" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="orderStatusType(row.status)" effect="light" size="small">
              {{ orderStatusLabel(row.status, '已调整') }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="creator" label="制单人" width="110">
          <template #default="{ row }">{{ dash(row.creator) }}</template>
        </el-table-column>
        <el-table-column prop="createTime" label="创建时间" width="170" align="center">
          <template #default="{ row }">{{ dash(row.createTime) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="170" fixed="right" align="center">
          <template #default="{ row }">
            <template v-if="Number(row.status) === 0">
              <el-button link type="success" size="small" @click="handleAudit(row)">审核</el-button>
              <el-button link type="warning" size="small" @click="handleVoid(row)">作废</el-button>
            </template>
            <el-button v-else link type="primary" size="small" @click="openDetail(row)">查看</el-button>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty description="暂无调整单" :image-size="90" />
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

    <!-- 新增 -->
    <el-dialog v-model="dialogVisible" title="新增库存调整单" width="640px" :close-on-click-modal="false" @closed="resetForm">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="90px">
        <el-form-item label="仓库" prop="warehouseId">
          <el-select v-model="form.warehouseId" placeholder="请选择仓库" filterable style="width: 100%" @change="onWarehouseChange">
            <el-option v-for="w in warehouses" :key="w.id" :label="`${w.warehouseCode} ${w.warehouseName}`" :value="w.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="库位" prop="locationId">
          <LocationSelect v-model="form.locationId" :warehouse-id="form.warehouseId" />
        </el-form-item>
        <el-form-item label="商品" prop="goodsId">
          <GoodsSelect v-model="form.goodsId" @change="onGoodsChange" />
        </el-form-item>
        <el-form-item label="批次号" :prop="Number(form.batchManaged) === 1 ? 'batchNo' : ''">
          <el-input v-model="form.batchNo" placeholder="批次管理商品必填" maxlength="64" />
        </el-form-item>
        <el-form-item label="调整类型" prop="adjustType">
          <el-radio-group v-model="form.adjustType">
            <el-radio-button v-for="t in ADJUST_TYPES" :key="t.value" :value="t.value">{{ t.label }}</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="调整数量" prop="adjustQty">
          <el-input-number v-model="form.adjustQty" :min="0" :precision="2" :controls="false" style="width: 100%" />
        </el-form-item>
        <el-form-item label="调整原因" prop="reason">
          <el-input v-model="form.reason" type="textarea" :rows="2" placeholder="如：货架破损报废 / 盘点差异修正" maxlength="255" show-word-limit />
        </el-form-item>
      </el-form>
      <div class="text-xs text-gray-500 -mt-2 mb-2 pl-24">
        提示：调整前数量由后端按当前库存快照生成，审核后按「盘盈 + / 盘亏 -」写入库存。
      </div>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handleSubmit">保存草稿</el-button>
      </template>
    </el-dialog>

    <!-- 详情 -->
    <el-dialog v-model="detailVisible" title="调整单详情" width="620px">
      <el-descriptions :column="2" border size="small">
        <el-descriptions-item label="调整单号">
          <span class="mono">{{ dash(detail?.orderNo) }}</span>
        </el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="orderStatusType(detail?.status)" size="small">
            {{ orderStatusLabel(detail?.status, '已调整') }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="仓库">{{ dash(detail?.warehouseName) }}</el-descriptions-item>
        <el-descriptions-item label="库位">{{ dash(detail?.locationCode) }}</el-descriptions-item>
        <el-descriptions-item label="商品">{{ dash(detail?.goodsName) }}</el-descriptions-item>
        <el-descriptions-item label="批次号">{{ dash(detail?.batchNo) }}</el-descriptions-item>
        <el-descriptions-item label="调整类型">{{ dictLabel(ADJUST_TYPES, detail?.adjustType) }}</el-descriptions-item>
        <el-descriptions-item label="调整数量">{{ fmtQty(detail?.adjustQty) }}</el-descriptions-item>
        <el-descriptions-item label="调整前">{{ fmtQty(detail?.beforeQty) }}</el-descriptions-item>
        <el-descriptions-item label="调整后">{{ fmtQty(detail?.afterQty) }}</el-descriptions-item>
        <el-descriptions-item label="制单人">{{ dash(detail?.creator) }}</el-descriptions-item>
        <el-descriptions-item label="创建时间">{{ dash(detail?.createTime) }}</el-descriptions-item>
        <el-descriptions-item label="审核人">{{ dash(detail?.auditor) }}</el-descriptions-item>
        <el-descriptions-item label="审核时间">{{ dash(detail?.auditTime) }}</el-descriptions-item>
        <el-descriptions-item label="原因" :span="2">{{ dash(detail?.reason) }}</el-descriptions-item>
      </el-descriptions>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, Refresh, Plus } from '@element-plus/icons-vue'
import { adjustApi, warehouseApi } from '@/api/wms'
import GoodsSelect from '@/views/wms/components/GoodsSelect.vue'
import LocationSelect from '@/views/wms/components/LocationSelect.vue'
import {
  ADJUST_TYPES,
  cleanParams,
  dash,
  dictLabel,
  dictType,
  fmtQty,
  num,
  orderStatusLabel,
  orderStatusType
} from '@/views/wms/components/common'

const loading = ref(false)
const list = ref([])
const total = ref(0)
const warehouses = ref([])
const query = reactive({ pageNum: 1, pageSize: 10, orderNo: '', status: null, adjustType: '', warehouseId: null })

async function loadList() {
  loading.value = true
  try {
    const data = await adjustApi.page(cleanParams(query))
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
  query.orderNo = ''
  query.status = null
  query.adjustType = ''
  query.warehouseId = null
  query.pageNum = 1
  loadList()
}

function handleSizeChange() {
  query.pageNum = 1
  loadList()
}

/* ------------------------------------------------------------ 新增 */
const dialogVisible = ref(false)
const submitting = ref(false)
const formRef = ref(null)
const form = reactive(emptyForm())

function emptyForm() {
  return {
    warehouseId: null,
    locationId: null,
    goodsId: null,
    batchNo: '',
    batchManaged: undefined,
    adjustType: 'profit',
    adjustQty: 1,
    reason: ''
  }
}

const rules = {
  warehouseId: [{ required: true, message: '请选择仓库', trigger: 'change' }],
  locationId: [{ required: true, message: '请选择库位', trigger: 'change' }],
  goodsId: [{ required: true, message: '请选择商品', trigger: 'change' }],
  batchNo: [
    {
      validator: (rule, value, callback) => {
        if (Number(form.batchManaged) === 1 && !String(value || '').trim()) {
          callback(new Error('批次管理商品必须填写批次号'))
          return
        }
        callback()
      },
      trigger: 'blur'
    }
  ],
  adjustType: [{ required: true, message: '请选择调整类型', trigger: 'change' }],
  adjustQty: [
    {
      validator: (rule, value, callback) => {
        if (!(num(value) > 0)) {
          callback(new Error('调整数量必须大于 0'))
          return
        }
        callback()
      },
      trigger: 'blur'
    }
  ],
  reason: [{ required: true, message: '请填写调整原因', trigger: 'blur' }]
}

function resetForm() {
  Object.assign(form, emptyForm())
  formRef.value?.clearValidate()
}

function openCreate() {
  resetForm()
  if (query.warehouseId) form.warehouseId = query.warehouseId
  dialogVisible.value = true
}

function onWarehouseChange() {
  form.locationId = null
}

function onGoodsChange(goods) {
  form.batchManaged = goods ? goods.batchManaged : undefined
  if (!goods) form.batchNo = ''
}

async function handleSubmit() {
  if (!formRef.value) return
  try {
    await formRef.value.validate()
  } catch {
    return
  }
  submitting.value = true
  const payload = {
    warehouseId: form.warehouseId,
    locationId: form.locationId,
    goodsId: form.goodsId,
    batchNo: form.batchNo || null,
    adjustType: form.adjustType,
    adjustQty: num(form.adjustQty),
    reason: form.reason
  }
  try {
    await adjustApi.save(payload)
    ElMessage.success('调整单已创建，审核后生效')
    dialogVisible.value = false
    loadList()
  } catch {
    // request 层已提示
  } finally {
    submitting.value = false
  }
}

/* ------------------------------------------------------------ 操作 */
async function handleAudit(row) {
  try {
    await ElMessageBox.confirm(
      `确认审核调整单「${row.orderNo}」？将按${row.adjustType === 'profit' ? '盘盈 +' : '盘亏 -'}${fmtQty(row.adjustQty)} 写入库存，不可撤销。`,
      '审核确认',
      { type: 'warning', confirmButtonText: '确定审核', cancelButtonText: '取消' }
    )
  } catch {
    return
  }
  try {
    await adjustApi.audit(row.id)
    ElMessage.success('调整已生效')
    loadList()
  } catch {
    // request 层已提示
  }
}

async function handleVoid(row) {
  try {
    await ElMessageBox.confirm(`确认作废调整单「${row.orderNo}」？`, '作废确认', {
      type: 'warning',
      confirmButtonText: '确定作废',
      cancelButtonText: '取消'
    })
  } catch {
    return
  }
  try {
    await adjustApi.voidOrder(row.id)
    ElMessage.success('已作废')
    loadList()
  } catch {
    // request 层已提示
  }
}

/* ------------------------------------------------------------ 详情 */
const detailVisible = ref(false)
const detail = ref(null)

async function openDetail(row) {
  detail.value = row
  detailVisible.value = true
  try {
    const data = await adjustApi.detail(row.id)
    detail.value = data?.order || data || row
  } catch {
    // request 层已提示
  }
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
