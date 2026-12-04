<template>
  <div class="page-container">
    <!-- 搜索区 -->
    <div class="wms-card p-4">
      <el-form :inline="true" :model="query" @submit.prevent>
        <el-form-item label="单号">
          <el-input v-model="query.orderNo" placeholder="移库单号" clearable style="width: 170px" @keyup.enter="handleSearch" />
        </el-form-item>
        <el-form-item label="仓库">
          <el-select v-model="query.warehouseId" placeholder="全部仓库" clearable filterable style="width: 170px">
            <el-option v-for="w in warehouses" :key="w.id" :label="`${w.warehouseCode} ${w.warehouseName}`" :value="w.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="query.status" placeholder="全部" clearable style="width: 120px">
            <el-option label="草稿" :value="0" />
            <el-option label="待审核" :value="1" />
            <el-option label="已移库" :value="2" />
            <el-option label="已作废" :value="3" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :icon="Search" @click="handleSearch">查询</el-button>
          <el-button :icon="Refresh" @click="handleReset">重置</el-button>
        </el-form-item>
        <el-form-item class="ml-auto">
          <el-button type="primary" :icon="Plus" @click="openCreate">新增移库单</el-button>
        </el-form-item>
      </el-form>
    </div>

    <!-- 表格区 -->
    <div class="wms-card p-4 mt-3">
      <el-table v-loading="loading" :data="list" border stripe row-key="id" class="w-full">
        <el-table-column prop="orderNo" label="移库单号" width="170">
          <template #default="{ row }">
            <span class="mono">{{ row.orderNo }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="warehouseName" label="仓库" min-width="110" show-overflow-tooltip>
          <template #default="{ row }">{{ dash(row.warehouseName) }}</template>
        </el-table-column>
        <el-table-column prop="fromLocationCode" label="源库位" width="130">
          <template #default="{ row }">
            <span class="mono">{{ dash(row.fromLocationCode) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="toLocationCode" label="目标库位" width="130">
          <template #default="{ row }">
            <span class="mono">{{ dash(row.toLocationCode) }}</span>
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
        <el-table-column prop="batchNo" label="批次号" width="130">
          <template #default="{ row }">
            <span class="mono">{{ dash(row.batchNo) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="数量" width="110" align="right">
          <template #default="{ row }">{{ fmtQty(row.quantity) }}</template>
        </el-table-column>
        <el-table-column label="状态" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="orderStatusType(row.status)" effect="light" size="small">
              {{ orderStatusLabel(row.status, '已移库') }}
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
              <el-button link type="danger" size="small" @click="handleDelete(row)">删除</el-button>
            </template>
            <el-button v-else link type="primary" size="small" @click="openDetail(row)">查看</el-button>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty description="暂无移库单" :image-size="90" />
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
    <el-dialog v-model="dialogVisible" title="新增移库单" width="640px" :close-on-click-modal="false" @closed="resetForm">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="90px">
        <el-form-item label="仓库" prop="warehouseId">
          <el-select v-model="form.warehouseId" placeholder="请选择仓库" filterable style="width: 100%" @change="onWarehouseChange">
            <el-option v-for="w in warehouses" :key="w.id" :label="`${w.warehouseCode} ${w.warehouseName}`" :value="w.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="源库位" prop="fromLocationId">
          <LocationSelect v-model="form.fromLocationId" :warehouse-id="form.warehouseId" />
        </el-form-item>
        <el-form-item label="目标库位" prop="toLocationId">
          <LocationSelect v-model="form.toLocationId" :warehouse-id="form.warehouseId" />
        </el-form-item>
        <el-form-item label="商品" prop="goodsId">
          <GoodsSelect v-model="form.goodsId" @change="onGoodsChange" />
        </el-form-item>
        <el-form-item label="批次号" :prop="Number(form.batchManaged) === 1 ? 'batchNo' : ''">
          <el-input v-model="form.batchNo" placeholder="批次管理商品必填" maxlength="64" />
        </el-form-item>
        <el-form-item label="移库数量" prop="quantity">
          <el-input-number v-model="form.quantity" :min="0" :precision="2" :controls="false" style="width: 100%" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" type="textarea" :rows="2" maxlength="500" show-word-limit />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handleSubmit">保存草稿</el-button>
      </template>
    </el-dialog>

    <!-- 详情 -->
    <el-dialog v-model="detailVisible" title="移库单详情" width="620px">
      <el-descriptions :column="2" border size="small">
        <el-descriptions-item label="移库单号">
          <span class="mono">{{ dash(detail?.orderNo) }}</span>
        </el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="orderStatusType(detail?.status)" size="small">
            {{ orderStatusLabel(detail?.status, '已移库') }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="仓库">{{ dash(detail?.warehouseName) }}</el-descriptions-item>
        <el-descriptions-item label="数量">{{ fmtQty(detail?.quantity) }}</el-descriptions-item>
        <el-descriptions-item label="源库位">{{ dash(detail?.fromLocationCode) }}</el-descriptions-item>
        <el-descriptions-item label="目标库位">{{ dash(detail?.toLocationCode) }}</el-descriptions-item>
        <el-descriptions-item label="商品">{{ dash(detail?.goodsName) }}</el-descriptions-item>
        <el-descriptions-item label="批次号">{{ dash(detail?.batchNo) }}</el-descriptions-item>
        <el-descriptions-item label="制单人">{{ dash(detail?.creator) }}</el-descriptions-item>
        <el-descriptions-item label="创建时间">{{ dash(detail?.createTime) }}</el-descriptions-item>
        <el-descriptions-item label="审核人">{{ dash(detail?.auditor) }}</el-descriptions-item>
        <el-descriptions-item label="审核时间">{{ dash(detail?.auditTime) }}</el-descriptions-item>
        <el-descriptions-item label="备注" :span="2">{{ dash(detail?.remark) }}</el-descriptions-item>
      </el-descriptions>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, Refresh, Plus } from '@element-plus/icons-vue'
import { transferApi, warehouseApi } from '@/api/wms'
import GoodsSelect from '@/views/wms/components/GoodsSelect.vue'
import LocationSelect from '@/views/wms/components/LocationSelect.vue'
import { cleanParams, dash, fmtQty, num, orderStatusLabel, orderStatusType } from '@/views/wms/components/common'

const loading = ref(false)
const list = ref([])
const total = ref(0)
const warehouses = ref([])
const query = reactive({ pageNum: 1, pageSize: 10, orderNo: '', status: null, warehouseId: null })

async function loadList() {
  loading.value = true
  try {
    const data = await transferApi.page(cleanParams(query))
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
    fromLocationId: null,
    toLocationId: null,
    goodsId: null,
    batchNo: '',
    batchManaged: undefined,
    quantity: 1,
    remark: ''
  }
}

const rules = {
  warehouseId: [{ required: true, message: '请选择仓库', trigger: 'change' }],
  fromLocationId: [{ required: true, message: '请选择源库位', trigger: 'change' }],
  toLocationId: [
    { required: true, message: '请选择目标库位', trigger: 'change' },
    {
      validator: (rule, value, callback) => {
        if (value && form.fromLocationId && Number(value) === Number(form.fromLocationId)) {
          callback(new Error('目标库位不能与源库位相同'))
          return
        }
        callback()
      },
      trigger: 'change'
    }
  ],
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
  quantity: [
    {
      validator: (rule, value, callback) => {
        if (!(num(value) > 0)) {
          callback(new Error('移库数量必须大于 0'))
          return
        }
        callback()
      },
      trigger: 'blur'
    }
  ]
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
  form.fromLocationId = null
  form.toLocationId = null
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
    fromLocationId: form.fromLocationId,
    toLocationId: form.toLocationId,
    goodsId: form.goodsId,
    batchNo: form.batchNo || null,
    quantity: num(form.quantity),
    remark: form.remark
  }
  try {
    const data = await transferApi.save(payload)
    ElMessage.success(data?.orderNo ? `移库单已创建：${data.orderNo}` : '移库单已创建')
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
      `确认审核移库单「${row.orderNo}」？源库位扣减、目标库位增加，不可撤销。`,
      '审核确认',
      { type: 'warning', confirmButtonText: '确定移库', cancelButtonText: '取消' }
    )
  } catch {
    return
  }
  try {
    await transferApi.audit(row.id)
    ElMessage.success('移库成功')
    loadList()
  } catch {
    // request 层已提示
  }
}

async function handleVoid(row) {
  try {
    await ElMessageBox.confirm(`确认作废移库单「${row.orderNo}」？`, '作废确认', {
      type: 'warning',
      confirmButtonText: '确定作废',
      cancelButtonText: '取消'
    })
  } catch {
    return
  }
  try {
    await transferApi.voidOrder(row.id)
    ElMessage.success('已作废')
    loadList()
  } catch {
    // request 层已提示
  }
}

async function handleDelete(row) {
  try {
    await ElMessageBox.confirm(`确认删除移库单「${row.orderNo}」？`, '删除确认', {
      type: 'warning',
      confirmButtonText: '确定删除',
      cancelButtonText: '取消'
    })
  } catch {
    return
  }
  try {
    await transferApi.remove(row.id)
    ElMessage.success('删除成功')
    if (list.value.length === 1 && query.pageNum > 1) query.pageNum -= 1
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
    const data = await transferApi.detail(row.id)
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
