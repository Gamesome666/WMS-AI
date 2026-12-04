<template>
  <div class="page-container">
    <!-- 搜索区 -->
    <div class="wms-card p-4">
      <el-form :inline="true" :model="query" @submit.prevent>
        <el-form-item label="单号">
          <el-input v-model="query.orderNo" placeholder="入库单号" clearable style="width: 170px" @keyup.enter="handleSearch" />
        </el-form-item>
        <el-form-item label="仓库">
          <el-select v-model="query.warehouseId" placeholder="全部仓库" clearable filterable style="width: 160px">
            <el-option v-for="w in warehouses" :key="w.id" :label="`${w.warehouseCode} ${w.warehouseName}`" :value="w.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="query.status" placeholder="全部" clearable style="width: 120px">
            <el-option v-for="st in ORDER_STATUS_OPTIONS" :key="st.value" :label="st.label" :value="st.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="来源">
          <el-select v-model="query.source" placeholder="全部来源" clearable style="width: 130px">
            <el-option v-for="opt in ORDER_SOURCES" :key="opt.value" :label="opt.label" :value="opt.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="创建时间">
          <el-date-picker
            v-model="dateRange"
            type="daterange"
            value-format="YYYY-MM-DD"
            start-placeholder="开始日期"
            end-placeholder="结束日期"
            style="width: 240px"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :icon="Search" @click="handleSearch">查询</el-button>
          <el-button :icon="Refresh" @click="handleReset">重置</el-button>
        </el-form-item>
        <el-form-item class="ml-auto">
          <button
            type="button"
            class="ai-entry"
            :class="{ 'is-active': query.source === 'ai' }"
            :title="`只看 AI 草稿（当前 ${aiCount} 张待人工审核）`"
            @click="filterAiDrafts"
          >
            <el-icon :size="14"><StarFilled /></el-icon>
            <span>AI 草稿</span>
            <span class="ai-entry-count num">{{ aiCount }}</span>
          </button>
          <el-button type="primary" :icon="Plus" @click="openCreate">新建入库单</el-button>
        </el-form-item>
      </el-form>
    </div>

    <!-- 表格区 -->
    <div class="wms-card p-4 mt-3">
      <el-table
        v-loading="loading"
        :data="list"
        border
        stripe
        row-key="id"
        class="w-full"
        :row-class-name="rowClassName"
      >
        <el-table-column prop="orderNo" label="入库单号" width="220">
          <template #default="{ row }">
            <span class="mono">{{ row.orderNo }}</span>
            <el-tag
              v-if="row.source === 'ai'"
              size="small"
              title="由 AI 助手生成，需人工提交与审核后才会影响库存"
              style="margin-left:6px;background:#f3e8ff;border-color:#d8b4fe;color:#7c3aed"
            >AI 草稿</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="warehouseName" label="仓库" min-width="120" show-overflow-tooltip>
          <template #default="{ row }">{{ dash(row.warehouseName) }}</template>
        </el-table-column>
        <el-table-column prop="supplierName" label="供应商" min-width="150" show-overflow-tooltip>
          <template #default="{ row }">{{ dash(row.supplierName) }}</template>
        </el-table-column>
        <el-table-column label="类型" width="110" align="center">
          <template #default="{ row }">
            <el-tag :type="dictType(INBOUND_TYPES, row.orderType)" effect="light" size="small">
              {{ dictLabel(INBOUND_TYPES, row.orderType) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="总数量" width="110" align="right">
          <template #default="{ row }">{{ fmtQty(row.totalQty) }}</template>
        </el-table-column>
        <el-table-column label="总金额" width="130" align="right">
          <template #default="{ row }">{{ fmtMoney(row.totalAmount) }}</template>
        </el-table-column>
        <el-table-column label="状态" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="orderStatusType(row.status)" effect="light" size="small">
              {{ orderStatusLabel(row.status, '已入库') }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="来源" width="100" align="center">
          <template #default="{ row }">
            <el-tag
              v-if="row.source === 'ai'"
              size="small"
              :title="AI_DRAFT_TIP"
              style="background: #f5f3ff; border-color: #ddd6fe; color: #7c3aed"
            >
              AI 草稿
            </el-tag>
            <el-tag v-else size="small" type="info" effect="plain" :title="'人工建单'">人工</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="creator" label="制单人" width="110">
          <template #default="{ row }">{{ dash(row.creator) }}</template>
        </el-table-column>
        <el-table-column prop="createTime" label="创建时间" width="170" align="center">
          <template #default="{ row }">{{ dash(row.createTime) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="230" fixed="right" align="center">
          <template #default="{ row }">
            <template v-if="Number(row.status) === 0">
              <el-button link type="primary" size="small" @click="openEdit(row)">编辑</el-button>
              <el-button link type="success" size="small" @click="handleSubmitOrder(row)">提交</el-button>
              <el-button link type="warning" size="small" @click="handleVoid(row)">作废</el-button>
              <el-button link type="danger" size="small" @click="handleDelete(row)">删除</el-button>
            </template>
            <template v-else-if="Number(row.status) === 1">
              <el-button link type="success" size="small" @click="handleAudit(row)">审核入库</el-button>
              <el-button link type="warning" size="small" @click="handleVoid(row)">作废</el-button>
            </template>
            <el-button v-else link type="primary" size="small" @click="openDetail(row)">查看</el-button>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty v-if="query.source === 'ai'" :image-size="90">
            <template #description>
              <span class="ai-empty">{{ aiDraftEmptyText('入库') }}</span>
            </template>
          </el-empty>
          <el-empty v-else description="暂无入库单" :image-size="90" />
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

    <!-- 新增 / 编辑 -->
    <el-dialog
      v-model="dialogVisible"
      :title="form.id ? '编辑入库单' : '新建入库单'"
      width="1180px"
      top="6vh"
      :close-on-click-modal="false"
      @closed="resetForm"
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="80px">
        <el-row :gutter="12">
          <el-col :span="8">
            <el-form-item label="仓库" prop="warehouseId">
              <el-select v-model="form.warehouseId" placeholder="请选择仓库" filterable style="width: 100%">
                <el-option v-for="w in warehouses" :key="w.id" :label="`${w.warehouseCode} ${w.warehouseName}`" :value="w.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="供应商">
              <el-select v-model="form.supplierId" placeholder="请选择供应商" clearable filterable style="width: 100%">
                <el-option v-for="s in suppliers" :key="s.id" :label="s.supplierName" :value="s.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="类型" prop="orderType">
              <el-select v-model="form.orderType" style="width: 100%">
                <el-option v-for="t in INBOUND_TYPES" :key="t.value" :label="t.label" :value="t.value" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="备注">
              <el-input v-model="form.remark" type="textarea" :rows="2" maxlength="500" show-word-limit />
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>

      <OrderDetailEditor :rows="form.details" :warehouse-id="form.warehouseId" />

      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handleSubmit">保存草稿</el-button>
      </template>
    </el-dialog>

    <!-- 详情抽屉 -->
    <el-drawer v-model="detailVisible" title="入库单详情" size="60%" @closed="detailOrder = null">
      <div v-loading="detailLoading">
        <el-descriptions :column="2" border size="small">
          <el-descriptions-item label="入库单号">
            <span class="mono">{{ dash(detailOrder?.orderNo) }}</span>
          </el-descriptions-item>
          <el-descriptions-item label="状态">
            <el-tag :type="orderStatusType(detailOrder?.status)" size="small">
              {{ orderStatusLabel(detailOrder?.status, '已入库') }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="仓库">{{ dash(detailOrder?.warehouseName) }}</el-descriptions-item>
          <el-descriptions-item label="供应商">{{ dash(detailOrder?.supplierName) }}</el-descriptions-item>
          <el-descriptions-item label="类型">
            {{ dictLabel(INBOUND_TYPES, detailOrder?.orderType) }}
          </el-descriptions-item>
          <el-descriptions-item label="来源">
            <el-tag
              v-if="detailOrder?.source === 'ai'"
              size="small"
              style="background: #f5f3ff; border-color: #ddd6fe; color: #7c3aed"
            >
              AI 草稿
            </el-tag>
            <span v-else>人工</span>
          </el-descriptions-item>
          <el-descriptions-item label="总数量">{{ fmtQty(detailOrder?.totalQty) }}</el-descriptions-item>
          <el-descriptions-item label="总金额">¥{{ fmtMoney(detailOrder?.totalAmount) }}</el-descriptions-item>
          <el-descriptions-item label="制单人">{{ dash(detailOrder?.creator) }}</el-descriptions-item>
          <el-descriptions-item label="创建时间">{{ dash(detailOrder?.createTime) }}</el-descriptions-item>
          <el-descriptions-item label="审核人">{{ dash(detailOrder?.auditor) }}</el-descriptions-item>
          <el-descriptions-item label="审核时间">{{ dash(detailOrder?.auditTime) }}</el-descriptions-item>
          <el-descriptions-item label="备注" :span="2">{{ dash(detailOrder?.remark) }}</el-descriptions-item>
        </el-descriptions>

        <div class="mt-4 mb-2 font-medium text-gray-700">商品明细</div>
        <el-table :data="detailList" border size="small">
          <el-table-column type="index" label="#" width="46" align="center" />
          <el-table-column prop="goodsCode" label="商品编码" width="130">
            <template #default="{ row }">
              <span class="mono">{{ dash(row.goodsCode) }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="goodsName" label="商品名称" min-width="180" show-overflow-tooltip />
          <el-table-column prop="locationCode" label="库位" width="130">
            <template #default="{ row }">
              <span class="mono">{{ dash(row.locationCode) }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="batchNo" label="批次号" width="130">
            <template #default="{ row }">{{ dash(row.batchNo) }}</template>
          </el-table-column>
          <el-table-column label="数量" width="100" align="right">
            <template #default="{ row }">{{ fmtQty(row.quantity) }}</template>
          </el-table-column>
          <el-table-column prop="unit" label="单位" width="70" align="center">
            <template #default="{ row }">{{ dash(row.unit) }}</template>
          </el-table-column>
          <el-table-column label="单价" width="100" align="right">
            <template #default="{ row }">{{ fmtMoney(row.price) }}</template>
          </el-table-column>
          <el-table-column label="金额" width="110" align="right">
            <template #default="{ row }">{{ fmtMoney(row.amount) }}</template>
          </el-table-column>
          <el-table-column prop="productionDate" label="生产日期" width="120" align="center">
            <template #default="{ row }">{{ dash(row.productionDate) }}</template>
          </el-table-column>
          <el-table-column prop="expiryDate" label="到期日" width="120" align="center">
            <template #default="{ row }">{{ dash(row.expiryDate) }}</template>
          </el-table-column>
          <template #empty>
            <el-empty description="无明细" :image-size="70" />
          </template>
        </el-table>
      </div>
    </el-drawer>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, Refresh, Plus, StarFilled } from '@element-plus/icons-vue'
import { inboundApi, supplierApi, warehouseApi } from '@/api/wms'
import OrderDetailEditor from '@/views/wms/components/OrderDetailEditor.vue'
import {
  AI_DRAFT_TIP,
  INBOUND_TYPES,
  ORDER_SOURCES,
  aiDraftEmptyText,
  cleanParams,
  dash,
  dictLabel,
  dictType,
  fmtMoney,
  fmtQty,
  num,
  orderStatusLabel,
  orderStatusType,
  pickDeepLink,
  queryId,
  queryOrderSource,
  queryOrderStatus,
  queryText
} from '@/views/wms/components/common'

const ORDER_STATUS_OPTIONS = [
  { value: 0, label: '草稿' },
  { value: 1, label: '待审核' },
  { value: 2, label: '已入库' },
  { value: 3, label: '已作废' }
]

/**
 * AI 浮窗 / 外部链接跳进来的 query（契约）：
 * /order/inbound?orderNo=&status=&source=&warehouseId=
 * 只接受白名单键，越界值（如 status=9）直接忽略。
 */
const DEEP_LINK_SPEC = {
  orderNo: queryText,
  status: queryOrderStatus,
  source: queryOrderSource,
  warehouseId: queryId
}

const route = useRoute()

const loading = ref(false)
const list = ref([])
const total = ref(0)
const warehouses = ref([])
const suppliers = ref([])
const dateRange = ref([])
const query = reactive({ pageNum: 1, pageSize: 10, orderNo: '', status: null, warehouseId: null, source: null })

/** 「⭐ AI 草稿」角标：page?source=ai&pageSize=1 的 total */
const aiCount = ref(0)
/** 深链定位到的那一单（列表里高亮） */
const focusedOrderNo = ref('')

async function loadList() {
  loading.value = true
  try {
    const params = cleanParams(query)
    if (dateRange.value && dateRange.value.length === 2) {
      params.beginTime = `${dateRange.value[0]} 00:00:00`
      params.endTime = `${dateRange.value[1]} 23:59:59`
    }
    const data = await inboundApi.page(params)
    list.value = data?.list || []
    total.value = data?.total || 0
  } catch {
    // request 层已提示
  } finally {
    loading.value = false
  }
  loadAiCount()
}

async function loadAiCount() {
  try {
    aiCount.value = await inboundApi.aiCount()
  } catch {
    aiCount.value = 0
  }
}

async function loadOptions() {
  try {
    const [warehouseData, supplierData] = await Promise.all([warehouseApi.list(), supplierApi.list()])
    warehouses.value = warehouseData || []
    suppliers.value = supplierData || []
  } catch {
    // request 层已提示
  }
}

function handleSearch() {
  query.pageNum = 1
  focusedOrderNo.value = ''
  loadList()
}

function handleReset() {
  query.orderNo = ''
  query.status = null
  query.source = null
  query.warehouseId = null
  dateRange.value = []
  query.pageNum = 1
  focusedOrderNo.value = ''
  loadList()
}

/** 「⭐ AI 草稿」入口：一键把来源筛选切到 ai */
function filterAiDrafts() {
  query.source = 'ai'
  query.pageNum = 1
  loadList()
}

/** 深链命中的行加高亮样式 */
function rowClassName({ row }) {
  return focusedOrderNo.value && row.orderNo === focusedOrderNo.value ? 'row-focused' : ''
}

function handleSizeChange() {
  query.pageNum = 1
  loadList()
}

/* ------------------------------------------------------------ 表单 */
const dialogVisible = ref(false)
const submitting = ref(false)
const formRef = ref(null)
const form = reactive(emptyForm())

function emptyForm() {
  return {
    id: null,
    warehouseId: null,
    supplierId: null,
    orderType: 'purchase',
    remark: '',
    details: []
  }
}

const rules = {
  warehouseId: [{ required: true, message: '请选择仓库', trigger: 'change' }],
  orderType: [{ required: true, message: '请选择入库类型', trigger: 'change' }]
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

async function openEdit(row) {
  resetForm()
  dialogVisible.value = true
  try {
    const data = await inboundApi.detail(row.id)
    const order = data?.order || {}
    Object.assign(form, {
      id: order.id ?? row.id,
      warehouseId: order.warehouseId ?? row.warehouseId,
      supplierId: order.supplierId ?? null,
      orderType: order.orderType || 'purchase',
      remark: order.remark || '',
      details: (data?.details || []).map((item) => ({
        id: item.id,
        goodsId: item.goodsId,
        goodsCode: item.goodsCode || '',
        goodsName: item.goodsName || '',
        unit: item.unit || '',
        batchManaged: item.batchManaged,
        locationId: item.locationId,
        locationCode: item.locationCode || '',
        batchNo: item.batchNo || '',
        quantity: num(item.quantity),
        price: num(item.price),
        productionDate: item.productionDate || null,
        expiryDate: item.expiryDate || null,
        remark: item.remark || ''
      }))
    })
  } catch {
    dialogVisible.value = false
  }
}

function validateDetails() {
  if (!form.details.length) {
    ElMessage.warning('请至少添加一行明细')
    return false
  }
  for (let index = 0; index < form.details.length; index += 1) {
    const row = form.details[index]
    const no = index + 1
    if (!row.goodsId) {
      ElMessage.warning(`第 ${no} 行请选择商品`)
      return false
    }
    if (!row.locationId) {
      ElMessage.warning(`第 ${no} 行请选择库位`)
      return false
    }
    if (!(num(row.quantity) > 0)) {
      ElMessage.warning(`第 ${no} 行数量必须大于 0`)
      return false
    }
    if (num(row.price) < 0) {
      ElMessage.warning(`第 ${no} 行单价不能为负数`)
      return false
    }
    if (Number(row.batchManaged) === 1 && !String(row.batchNo || '').trim()) {
      ElMessage.warning(`第 ${no} 行商品为批次管理，必须填写批次号`)
      return false
    }
  }
  return true
}

async function handleSubmit() {
  if (!formRef.value) return
  try {
    await formRef.value.validate()
  } catch {
    return
  }
  if (!validateDetails()) return
  submitting.value = true
  const payload = {
    warehouseId: form.warehouseId,
    supplierId: form.supplierId,
    orderType: form.orderType,
    remark: form.remark,
    details: form.details.map((row) => {
      const item = {
        goodsId: row.goodsId,
        locationId: row.locationId,
        batchNo: row.batchNo || null,
        quantity: num(row.quantity),
        price: num(row.price),
        remark: row.remark || null
      }
      // 后端 inbound/{id} 的明细未返回生产日期/到期日，编辑时若无值则不下发该字段，
      // 避免把库里已有的日期覆盖成 null（新增时等价于不填）
      if (row.productionDate) item.productionDate = row.productionDate
      if (row.expiryDate) item.expiryDate = row.expiryDate
      return item
    })
  }
  try {
    if (form.id) {
      await inboundApi.update(form.id, payload)
      ElMessage.success('修改成功')
    } else {
      const data = await inboundApi.save(payload)
      ElMessage.success(data?.orderNo ? `草稿已创建：${data.orderNo}` : '草稿已创建')
    }
    dialogVisible.value = false
    loadList()
  } catch {
    // request 层已提示
  } finally {
    submitting.value = false
  }
}

/* ------------------------------------------------------------ 状态操作 */
async function handleSubmitOrder(row) {
  try {
    await ElMessageBox.confirm(`确认提交入库单「${row.orderNo}」进入待审核？`, '提交确认', {
      type: 'warning',
      confirmButtonText: '确定提交',
      cancelButtonText: '取消'
    })
  } catch {
    return
  }
  try {
    await inboundApi.submit(row.id)
    ElMessage.success('已提交待审核')
    loadList()
  } catch {
    // request 层已提示
  }
}

async function handleAudit(row) {
  try {
    await ElMessageBox.confirm(
      `确认审核入库单「${row.orderNo}」？审核后将写入库存，不可撤销。`,
      '审核确认',
      { type: 'warning', confirmButtonText: '确定入库', cancelButtonText: '取消' }
    )
  } catch {
    return
  }
  try {
    await inboundApi.audit(row.id)
    ElMessage.success('入库成功')
    loadList()
  } catch {
    // request 层已提示
  }
}

async function handleVoid(row) {
  try {
    await ElMessageBox.confirm(`确认作废入库单「${row.orderNo}」？`, '作废确认', {
      type: 'warning',
      confirmButtonText: '确定作废',
      cancelButtonText: '取消'
    })
  } catch {
    return
  }
  try {
    await inboundApi.voidOrder(row.id)
    ElMessage.success('已作废')
    loadList()
  } catch {
    // request 层已提示
  }
}

async function handleDelete(row) {
  try {
    await ElMessageBox.confirm(`确认删除草稿「${row.orderNo}」？删除后不可恢复。`, '删除确认', {
      type: 'warning',
      confirmButtonText: '确定删除',
      cancelButtonText: '取消'
    })
  } catch {
    return
  }
  try {
    await inboundApi.remove(row.id)
    ElMessage.success('删除成功')
    if (list.value.length === 1 && query.pageNum > 1) query.pageNum -= 1
    loadList()
  } catch {
    // request 层已提示
  }
}

/* ------------------------------------------------------------ 详情 */
const detailVisible = ref(false)
const detailLoading = ref(false)
const detailOrder = ref(null)
const detailList = ref([])

async function openDetail(row) {
  detailVisible.value = true
  detailLoading.value = true
  detailOrder.value = row
  detailList.value = []
  try {
    const data = await inboundApi.detail(row.id)
    detailOrder.value = data?.order || row
    detailList.value = data?.details || []
  } catch {
    // request 层已提示
  } finally {
    detailLoading.value = false
  }
}

/* ------------------------------------------------------- AI 深链跳转 */
/**
 * 把 query 预填到筛选表单并只查一次（靠 onMounted，不 watch route.query，天然不会循环）。
 * 注意：这里**保留** URL 上的 query 不清洗——layout 的 <router-view :key="fullPath">
 * 会因 fullPath 变化重建页面，router.replace 清 query 等于二次挂载、筛选状态全丢。
 * 保留 query 的副作用正好是用户想要的：刷新/转发链接后筛选条件还在。
 */
function applyDeepLink(deep) {
  if (deep.orderNo) {
    query.orderNo = deep.orderNo
    focusedOrderNo.value = deep.orderNo
  }
  if (deep.status !== undefined) query.status = deep.status
  if (deep.source) query.source = deep.source
  if (deep.warehouseId !== undefined) query.warehouseId = deep.warehouseId
}

/** 深链单号：列表里高亮该行，并直接打开详情抽屉定位 */
function focusOrderRow(orderNo) {
  const hit = list.value.find((row) => row.orderNo === orderNo)
  if (hit) {
    openDetail(hit)
    return
  }
  if (!list.value.length) ElMessage.warning(`未找到入库单 ${orderNo}，可能已被删除或无权查看`)
}

onMounted(async () => {
  const deep = pickDeepLink(route.query, DEEP_LINK_SPEC)
  if (Object.keys(deep).length) applyDeepLink(deep)
  await Promise.all([loadOptions(), loadList()])
  if (deep.orderNo) focusOrderRow(deep.orderNo)
})
</script>

<style scoped>
.mono {
  font-family: Consolas, Monaco, 'Courier New', monospace;
}

.num {
  font-variant-numeric: tabular-nums;
  font-feature-settings: 'tnum' 1;
}

/* -------------------------------------------------- AI 草稿入口（徽标按钮） */
.ai-entry {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  margin-right: 8px;
  padding: 0 12px;
  border-radius: 8px;
  border: 1px solid #ddd6fe;
  background: linear-gradient(135deg, #f5f3ff 0%, #ede9fe 100%);
  color: #6d28d9;
  font-size: 13px;
  font-weight: 500;
  line-height: 1;
  cursor: pointer;
  transition: border-color 0.18s ease, box-shadow 0.18s ease, transform 0.18s ease;
}

.ai-entry:hover {
  border-color: #c4b5fd;
  box-shadow: 0 4px 12px rgba(124, 58, 237, 0.18);
  transform: translateY(-1px);
}

.ai-entry:focus-visible {
  outline: 2px solid #7c3aed;
  outline-offset: 2px;
}

.ai-entry.is-active {
  border-color: #6d28d9;
  background: linear-gradient(135deg, #7c3aed 0%, #6d28d9 100%);
  color: #fff;
}

.ai-entry-count {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 20px;
  height: 18px;
  padding: 0 5px;
  border-radius: 9px;
  background: #ede9fe;
  color: #7c3aed;
  font-size: 11.5px;
  font-weight: 600;
}

.ai-entry.is-active .ai-entry-count {
  background: rgba(255, 255, 255, 0.24);
  color: #fff;
}

/* ------------------------------------------------------------- AI 空态文案 */
.ai-empty {
  display: inline-block;
  max-width: 560px;
  color: #64748b;
  line-height: 1.7;
  text-align: left;
}

/* --------------------------------------------------------- 深链命中行高亮 */
:deep(.el-table .row-focused > td.el-table__cell) {
  background: #f5f3ff !important;
}
</style>
