<template>
  <div class="page-container">
    <!-- 搜索区 -->
    <div class="wms-card p-4">
      <el-form :inline="true" :model="query" @submit.prevent>
        <el-form-item label="单号">
          <el-input v-model="query.orderNo" placeholder="盘点单号" clearable style="width: 170px" @keyup.enter="handleSearch" />
        </el-form-item>
        <el-form-item label="仓库">
          <el-select v-model="query.warehouseId" placeholder="全部仓库" clearable filterable style="width: 170px">
            <el-option v-for="w in warehouses" :key="w.id" :label="`${w.warehouseCode} ${w.warehouseName}`" :value="w.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="query.status" placeholder="全部" clearable style="width: 120px">
            <el-option label="草稿" :value="0" />
            <el-option label="盘点中" :value="1" />
            <el-option label="已完成" :value="2" />
            <el-option label="已作废" :value="3" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :icon="Search" @click="handleSearch">查询</el-button>
          <el-button :icon="Refresh" @click="handleReset">重置</el-button>
        </el-form-item>
        <el-form-item class="ml-auto">
          <el-button type="primary" :icon="Plus" @click="openCreate">新建盘点单</el-button>
        </el-form-item>
      </el-form>
    </div>

    <!-- 表格区 -->
    <div class="wms-card p-4 mt-3">
      <el-table v-loading="loading" :data="list" border stripe row-key="id" class="w-full">
        <el-table-column prop="orderNo" label="盘点单号" width="170">
          <template #default="{ row }">
            <span class="mono">{{ row.orderNo }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="warehouseName" label="仓库" min-width="120" show-overflow-tooltip>
          <template #default="{ row }">{{ dash(row.warehouseName) }}</template>
        </el-table-column>
        <el-table-column label="盘点类型" width="110" align="center">
          <template #default="{ row }">
            <el-tag :type="dictType(CHECK_TYPES, row.checkType)" effect="light" size="small">
              {{ dictLabel(CHECK_TYPES, row.checkType) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="checkStatusType(row.status)" effect="light" size="small">
              {{ checkStatusLabel(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="明细数" width="100" align="right">
          <template #default="{ row }">{{ fmtQty(row.totalItems) }}</template>
        </el-table-column>
        <el-table-column label="差异数" width="100" align="right">
          <template #default="{ row }">
            <span :class="num(row.diffItems) > 0 ? 'text-red-600 font-medium' : ''">{{ fmtQty(row.diffItems) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="creator" label="制单人" width="110">
          <template #default="{ row }">{{ dash(row.creator) }}</template>
        </el-table-column>
        <el-table-column prop="checker" label="盘点人" width="110">
          <template #default="{ row }">{{ dash(row.checker) }}</template>
        </el-table-column>
        <el-table-column prop="createTime" label="创建时间" width="170" align="center">
          <template #default="{ row }">{{ dash(row.createTime) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="210" fixed="right" align="center">
          <template #default="{ row }">
            <template v-if="Number(row.status) === 0 || Number(row.status) === 1">
              <el-button link type="primary" size="small" @click="openJob(row)">盘点作业</el-button>
              <el-button link type="warning" size="small" @click="handleVoid(row)">作废</el-button>
            </template>
            <el-button v-else link type="primary" size="small" @click="openJob(row)">查看明细</el-button>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty description="暂无盘点单" :image-size="90" />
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

    <!-- 新建盘点单 -->
    <el-dialog v-model="dialogVisible" title="新建盘点单" width="640px" :close-on-click-modal="false" @closed="resetForm">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="90px">
        <el-form-item label="仓库" prop="warehouseId">
          <el-select v-model="form.warehouseId" placeholder="请选择仓库" filterable style="width: 100%" @change="onWarehouseChange">
            <el-option v-for="w in warehouses" :key="w.id" :label="`${w.warehouseCode} ${w.warehouseName}`" :value="w.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="盘点类型" prop="checkType">
          <el-radio-group v-model="form.checkType">
            <el-radio-button v-for="t in CHECK_TYPES" :key="t.value" :value="t.value">{{ t.label }}</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item v-if="form.checkType === 'partial'" label="盘点库位">
          <el-select
            v-model="form.locationIds"
            multiple
            filterable
            collapse-tags
            collapse-tags-tooltip
            :disabled="!form.warehouseId"
            :placeholder="form.warehouseId ? '不选则按全部库位抽盘' : '请先选择仓库'"
            style="width: 100%"
          >
            <el-option v-for="loc in locationOptions" :key="loc.id" :label="loc.label" :value="loc.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" type="textarea" :rows="2" maxlength="500" show-word-limit />
        </el-form-item>
      </el-form>
      <div class="text-xs text-gray-500 -mt-2 pl-24">
        提示：新建后会按当前库存快照生成盘点明细，全盘覆盖该仓库全部库位。
      </div>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handleSubmit">生成盘点明细</el-button>
      </template>
    </el-dialog>

    <!-- 盘点作业 -->
    <el-dialog
      v-model="jobVisible"
      :title="`盘点作业 · ${jobOrder?.orderNo || ''}`"
      width="1120px"
      top="6vh"
      :close-on-click-modal="false"
    >
      <div v-loading="jobLoading">
        <el-descriptions :column="4" border size="small" class="mb-3">
          <el-descriptions-item label="仓库">{{ dash(jobOrder?.warehouseName) }}</el-descriptions-item>
          <el-descriptions-item label="类型">{{ dictLabel(CHECK_TYPES, jobOrder?.checkType) }}</el-descriptions-item>
          <el-descriptions-item label="状态">
            <el-tag :type="checkStatusType(jobOrder?.status)" size="small">{{ checkStatusLabel(jobOrder?.status) }}</el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="差异数">{{ fmtQty(jobOrder?.diffItems) }}</el-descriptions-item>
        </el-descriptions>

        <div class="flex items-center justify-between mb-2">
          <span class="font-medium text-gray-700">
            盘点明细（共 {{ jobDetails.length }} 行）
            <span v-if="uncountedCount > 0" class="text-orange-600 font-normal text-xs ml-2">
              未盘 {{ uncountedCount }} 行
            </span>
          </span>
          <span class="text-xs text-gray-500">
            差异 = 实盘 - 账面；
            <span class="text-green-600">盘盈</span> /
            <span class="text-red-600">盘亏</span>
          </span>
        </div>

        <el-table :data="jobDetails" border size="small" max-height="420" class="w-full">
          <el-table-column type="index" label="#" width="46" align="center" />
          <el-table-column prop="locationCode" label="库位" width="130">
            <template #default="{ row }">
              <span class="mono">{{ dash(row.locationCode) }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="goodsCode" label="商品编码" width="130">
            <template #default="{ row }">
              <span class="mono">{{ dash(row.goodsCode) }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="goodsName" label="商品名称" min-width="170" show-overflow-tooltip>
            <template #default="{ row }">{{ dash(row.goodsName) }}</template>
          </el-table-column>
          <el-table-column prop="batchNo" label="批次号" width="120">
            <template #default="{ row }">
              <span class="mono">{{ dash(row.batchNo) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="账面数量" width="110" align="right">
            <template #default="{ row }">{{ fmtQty(row.bookQty) }}</template>
          </el-table-column>
          <el-table-column label="实盘数量" width="140">
            <template #default="{ row }">
              <el-input-number
                v-model="row.actualQty"
                :min="0"
                :precision="2"
                :controls="false"
                :disabled="!editable"
                placeholder="未盘"
                style="width: 100%"
                @change="recalc(row)"
              />
            </template>
          </el-table-column>
          <el-table-column label="差异" width="110" align="right">
            <template #default="{ row }">
              <span v-if="row.actualQty === null || row.actualQty === undefined" class="text-gray-400">未盘</span>
              <span
                v-else
                :class="num(row.actualQty) - num(row.bookQty) > 0
                  ? 'text-green-600 font-medium'
                  : num(row.actualQty) - num(row.bookQty) < 0
                    ? 'text-red-600 font-medium'
                    : 'text-gray-500'"
              >
                {{ diffText(row) }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="备注" min-width="150">
            <template #default="{ row }">
              <el-input v-model="row.remark" :disabled="!editable" placeholder="选填" maxlength="255" />
            </template>
          </el-table-column>
          <template #empty>
            <el-empty description="无盘点明细，请先在仓库中建立库存" :image-size="70" />
          </template>
        </el-table>
      </div>

      <template #footer>
        <el-button @click="jobVisible = false">关闭</el-button>
        <el-button v-if="editable" type="primary" plain :loading="jobSaving" @click="saveDetails">保存实盘数</el-button>
        <el-button v-if="editable" type="success" :loading="jobFinishing" @click="finishCheck">完成盘点</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, Refresh, Plus } from '@element-plus/icons-vue'
import { checkApi, locationApi, warehouseApi } from '@/api/wms'
import {
  CHECK_TYPES,
  cleanParams,
  dash,
  dictLabel,
  dictType,
  fmtQty,
  num
} from '@/views/wms/components/common'

const CHECK_STATUS = {
  0: { label: '草稿', type: 'info' },
  1: { label: '盘点中', type: 'warning' },
  2: { label: '已完成', type: 'success' },
  3: { label: '已作废', type: 'danger' }
}

function checkStatusLabel(status) {
  return CHECK_STATUS[Number(status)]?.label || '-'
}

function checkStatusType(status) {
  return CHECK_STATUS[Number(status)]?.type || 'info'
}

const loading = ref(false)
const list = ref([])
const total = ref(0)
const warehouses = ref([])
const locationOptions = ref([])
const query = reactive({ pageNum: 1, pageSize: 10, orderNo: '', status: null, warehouseId: null })

async function loadList() {
  loading.value = true
  try {
    const data = await checkApi.page(cleanParams(query))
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

/* ------------------------------------------------------------ 新建 */
const dialogVisible = ref(false)
const submitting = ref(false)
const formRef = ref(null)
const form = reactive(emptyForm())

function emptyForm() {
  return { warehouseId: null, checkType: 'partial', locationIds: [], remark: '' }
}

const rules = {
  warehouseId: [{ required: true, message: '请选择仓库', trigger: 'change' }],
  checkType: [{ required: true, message: '请选择盘点类型', trigger: 'change' }]
}

function resetForm() {
  Object.assign(form, emptyForm())
  locationOptions.value = []
  formRef.value?.clearValidate()
}

function openCreate() {
  resetForm()
  if (query.warehouseId) {
    form.warehouseId = query.warehouseId
    onWarehouseChange(query.warehouseId)
  }
  dialogVisible.value = true
}

async function onWarehouseChange(warehouseId) {
  form.locationIds = []
  locationOptions.value = []
  if (!warehouseId) return
  try {
    const data = await locationApi.options(warehouseId)
    locationOptions.value = (data || []).map((item) => ({
      id: item.id,
      label: item.code && item.label && !String(item.label).includes(item.code)
        ? `${item.code} ${item.label}`
        : item.label || item.code
    }))
  } catch {
    locationOptions.value = []
  }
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
    checkType: form.checkType,
    remark: form.remark
  }
  if (form.checkType === 'partial' && form.locationIds.length) {
    payload.locationIds = form.locationIds
  }
  try {
    const data = await checkApi.save(payload)
    ElMessage.success(data?.orderNo ? `盘点单已生成：${data.orderNo}` : '盘点单已生成')
    dialogVisible.value = false
    loadList()
  } catch {
    // request 层已提示
  } finally {
    submitting.value = false
  }
}

/* ------------------------------------------------------------ 作业 */
const jobVisible = ref(false)
const jobLoading = ref(false)
const jobSaving = ref(false)
const jobFinishing = ref(false)
const jobOrder = ref(null)
const jobDetails = ref([])

const editable = computed(() => {
  const status = Number(jobOrder.value?.status)
  return status === 0 || status === 1
})

// 未录入实盘数的行数（后端允许存在未盘行：完成盘点时不产生差异，不报错）
const uncountedCount = computed(
  () => jobDetails.value.filter((row) => row.actualQty === null || row.actualQty === undefined).length
)

function recalc(row) {
  if (row.actualQty === null || row.actualQty === undefined || row.actualQty === '') {
    row.diffQty = null
  } else {
    row.diffQty = num(row.actualQty) - num(row.bookQty)
  }
}

function diffText(row) {
  const diff = num(row.actualQty) - num(row.bookQty)
  return `${diff > 0 ? '+' : ''}${fmtQty(diff)}`
}

async function openJob(row) {
  jobVisible.value = true
  jobLoading.value = true
  jobOrder.value = row
  jobDetails.value = []
  try {
    const data = await checkApi.detail(row.id)
    jobOrder.value = data?.order || row
    jobDetails.value = (data?.details || []).map((item) => ({
      ...item,
      actualQty: item.actualQty === null || item.actualQty === undefined ? null : num(item.actualQty),
      bookQty: num(item.bookQty)
    }))
  } catch {
    // request 层已提示
  } finally {
    jobLoading.value = false
  }
}

async function reloadJob() {
  if (!jobOrder.value) return
  const id = jobOrder.value.id
  try {
    const data = await checkApi.detail(id)
    jobOrder.value = data?.order || jobOrder.value
    jobDetails.value = (data?.details || []).map((item) => ({
      ...item,
      actualQty: item.actualQty === null || item.actualQty === undefined ? null : num(item.actualQty),
      bookQty: num(item.bookQty)
    }))
  } catch {
    // request 层已提示
  }
}

async function saveDetails() {
  if (!jobDetails.value.length) {
    ElMessage.warning('当前没有可保存的盘点明细')
    return
  }
  jobSaving.value = true
  try {
    const payload = jobDetails.value.map((row) => ({
      id: row.id,
      actualQty: row.actualQty === null || row.actualQty === undefined ? null : num(row.actualQty),
      remark: row.remark || null
    }))
    await checkApi.saveDetail(jobOrder.value.id, payload)
    ElMessage.success('实盘数已保存')
    await reloadJob()
    loadList()
  } catch {
    // request 层已提示
  } finally {
    jobSaving.value = false
  }
}

async function finishCheck() {
  const uncounted = uncountedCount.value
  const tip = uncounted > 0
    ? `还有 ${uncounted} 行未录入实盘数。完成后这些行按账面数量处理、不产生差异（后端允许未盘行），确认完成盘点？`
    : '全部明细已录入实盘数，确认完成盘点？将按差异写入库存与流水，不可撤销。'
  try {
    await ElMessageBox.confirm(tip, '完成盘点', { type: 'warning', confirmButtonText: '确定完成', cancelButtonText: '取消' })
  } catch {
    return
  }
  jobFinishing.value = true
  try {
    await checkApi.finish(jobOrder.value.id)
    ElMessage.success('盘点已完成')
    jobVisible.value = false
    loadList()
  } catch {
    // request 层已提示
  } finally {
    jobFinishing.value = false
  }
}

async function handleVoid(row) {
  try {
    await ElMessageBox.confirm(`确认作废盘点单「${row.orderNo}」？`, '作废确认', {
      type: 'warning',
      confirmButtonText: '确定作废',
      cancelButtonText: '取消'
    })
  } catch {
    return
  }
  try {
    await checkApi.voidOrder(row.id)
    ElMessage.success('已作废')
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
