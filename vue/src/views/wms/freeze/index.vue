<template>
  <div class="page-container">
    <!-- 搜索区 -->
    <div class="wms-card p-4">
      <el-form :inline="true" :model="query" @submit.prevent>
        <el-form-item label="单号">
          <el-input v-model="query.orderNo" placeholder="冻结单号" clearable style="width: 170px" @keyup.enter="handleSearch" />
        </el-form-item>
        <el-form-item label="仓库">
          <el-select v-model="query.warehouseId" placeholder="全部仓库" clearable filterable style="width: 170px">
            <el-option v-for="w in warehouses" :key="w.id" :label="`${w.warehouseCode} ${w.warehouseName}`" :value="w.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="商品">
          <div style="width: 200px">
            <GoodsSelect v-model="query.goodsId" placeholder="输入编码/名称" />
          </div>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="query.status" placeholder="全部" clearable style="width: 130px">
            <el-option v-for="st in FREEZE_STATUS" :key="st.value" :label="st.label" :value="st.value" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :icon="Search" @click="handleSearch">查询</el-button>
          <el-button :icon="Refresh" @click="handleReset">重置</el-button>
        </el-form-item>
        <el-form-item class="ml-auto">
          <el-button type="primary" :icon="Plus" @click="openCreate">新增冻结</el-button>
        </el-form-item>
      </el-form>
    </div>

    <!-- 表格区 -->
    <div class="wms-card p-4 mt-3">
      <el-table v-loading="loading" :data="list" border stripe row-key="id" class="w-full">
        <el-table-column prop="orderNo" label="冻结单号" width="170">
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
        <el-table-column label="冻结数量" width="110" align="right">
          <template #default="{ row }">
            <span class="text-orange-600 font-medium">{{ fmtQty(row.freezeQty) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="dictType(FREEZE_STATUS, row.status)" effect="light" size="small">
              {{ dictLabel(FREEZE_STATUS, row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="reason" label="冻结原因" min-width="160" show-overflow-tooltip>
          <template #default="{ row }">{{ dash(row.reason) }}</template>
        </el-table-column>
        <el-table-column prop="creator" label="操作人" width="110">
          <template #default="{ row }">{{ dash(row.creator) }}</template>
        </el-table-column>
        <el-table-column prop="createTime" label="冻结时间" width="170" align="center">
          <template #default="{ row }">{{ dash(row.createTime) }}</template>
        </el-table-column>
        <el-table-column prop="unfreezeTime" label="解冻时间" width="170" align="center">
          <template #default="{ row }">{{ dash(row.unfreezeTime) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="110" fixed="right" align="center">
          <template #default="{ row }">
            <el-button
              v-if="Number(row.status) === 1"
              link
              type="success"
              size="small"
              @click="handleUnfreeze(row)"
            >
              解冻
            </el-button>
            <span v-else class="text-xs text-gray-400">已解冻</span>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty description="暂无冻结单" :image-size="90" />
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

    <!-- 新增冻结 -->
    <el-dialog v-model="dialogVisible" title="新增库存冻结" width="640px" :close-on-click-modal="false" @closed="resetForm">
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
        <el-form-item label="冻结数量" prop="freezeQty">
          <el-input-number v-model="form.freezeQty" :min="0" :precision="2" :controls="false" style="width: 100%" />
        </el-form-item>
        <el-form-item label="冻结原因" prop="reason">
          <el-input v-model="form.reason" type="textarea" :rows="2" placeholder="如：客户待检 / 质量问题暂扣" maxlength="255" show-word-limit />
        </el-form-item>
      </el-form>
      <div class="text-xs text-gray-500 -mt-2 pl-24">
        提示：冻结数量不得超过该库位可用量（在库量 - 冻结量），解冻后可用量恢复。
      </div>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handleSubmit">确定冻结</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, Refresh, Plus } from '@element-plus/icons-vue'
import { freezeApi, warehouseApi } from '@/api/wms'
import GoodsSelect from '@/views/wms/components/GoodsSelect.vue'
import LocationSelect from '@/views/wms/components/LocationSelect.vue'
import {
  FREEZE_STATUS,
  cleanParams,
  dash,
  dictLabel,
  dictType,
  fmtQty,
  num
} from '@/views/wms/components/common'

const loading = ref(false)
const list = ref([])
const total = ref(0)
const warehouses = ref([])
const query = reactive({ pageNum: 1, pageSize: 10, orderNo: '', status: null, warehouseId: null, goodsId: null })

async function loadList() {
  loading.value = true
  try {
    const data = await freezeApi.page(cleanParams(query))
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
  query.goodsId = null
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
    freezeQty: 1,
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
  freezeQty: [
    {
      validator: (rule, value, callback) => {
        if (!(num(value) > 0)) {
          callback(new Error('冻结数量必须大于 0'))
          return
        }
        callback()
      },
      trigger: 'blur'
    }
  ],
  reason: [{ required: true, message: '请填写冻结原因', trigger: 'blur' }]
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
    freezeQty: num(form.freezeQty),
    reason: form.reason
  }
  try {
    const data = await freezeApi.save(payload)
    ElMessage.success(data?.orderNo ? `冻结成功：${data.orderNo}` : '冻结成功')
    dialogVisible.value = false
    loadList()
  } catch {
    // request 层已提示（可用量不足等）
  } finally {
    submitting.value = false
  }
}

/* ------------------------------------------------------------ 解冻 */
async function handleUnfreeze(row) {
  try {
    await ElMessageBox.confirm(
      `确认解冻冻结单「${row.orderNo}」？解冻数量 ${fmtQty(row.freezeQty)} 将恢复为可用。`,
      '解冻确认',
      { type: 'warning', confirmButtonText: '确定解冻', cancelButtonText: '取消' }
    )
  } catch {
    return
  }
  try {
    await freezeApi.unfreeze(row.id)
    ElMessage.success('解冻成功')
    loadList()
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
