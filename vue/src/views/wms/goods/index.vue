<template>
  <div class="page-container">
    <!-- 搜索区 -->
    <div class="wms-card p-4">
      <el-form :inline="true" :model="query" @submit.prevent>
        <el-form-item label="编码/名称">
          <el-input v-model="query.keyword" placeholder="商品编码或名称" clearable style="width: 190px" @keyup.enter="handleSearch" />
        </el-form-item>
        <el-form-item label="分类">
          <el-tree-select
            v-model="query.categoryId"
            :data="categoryTree"
            node-key="value"
            :props="{ label: 'label', children: 'children' }"
            check-strictly
            filterable
            clearable
            default-expand-all
            placeholder="全部分类"
            style="width: 190px"
          />
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="query.status" placeholder="全部" clearable style="width: 110px">
            <el-option label="启用" :value="1" />
            <el-option label="停用" :value="0" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :icon="Search" @click="handleSearch">查询</el-button>
          <el-button :icon="Refresh" @click="handleReset">重置</el-button>
        </el-form-item>
        <el-form-item class="ml-auto">
          <el-button type="primary" :icon="Plus" @click="openCreate">新增商品</el-button>
        </el-form-item>
      </el-form>
    </div>

    <!-- 表格区 -->
    <div class="wms-card p-4 mt-3">
      <el-table v-loading="loading" :data="list" border stripe row-key="id" class="w-full">
        <el-table-column prop="goodsCode" label="商品编码" width="130">
          <template #default="{ row }">
            <span class="mono">{{ row.goodsCode }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="goodsName" label="商品名称" min-width="200" show-overflow-tooltip />
        <el-table-column prop="categoryName" label="分类" min-width="130" show-overflow-tooltip>
          <template #default="{ row }">{{ dash(row.categoryName) }}</template>
        </el-table-column>
        <el-table-column prop="spec" label="规格" min-width="130" show-overflow-tooltip>
          <template #default="{ row }">{{ dash(row.spec) }}</template>
        </el-table-column>
        <el-table-column prop="unit" label="单位" width="80" align="center">
          <template #default="{ row }">{{ dash(row.unit) }}</template>
        </el-table-column>
        <el-table-column prop="barcode" label="条码" width="150">
          <template #default="{ row }">
            <span class="mono">{{ dash(row.barcode) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="brand" label="品牌" width="120" show-overflow-tooltip>
          <template #default="{ row }">{{ dash(row.brand) }}</template>
        </el-table-column>
        <el-table-column label="安全库存(下限~上限)" width="180" align="right">
          <template #default="{ row }">
            <span class="text-xs">
              {{ fmtQty(row.safetyStockMin) }} ~ {{ fmtQty(row.safetyStockMax) }} {{ row.unit || '' }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="保质期" width="100" align="center">
          <template #default="{ row }">
            <span v-if="Number(row.shelfLifeDays) > 0">{{ row.shelfLifeDays }} 天</span>
            <span v-else class="text-gray-400">不管控</span>
          </template>
        </el-table-column>
        <el-table-column label="批次管理" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="Number(row.batchManaged) === 1 ? 'warning' : 'info'" effect="plain" size="small">
              {{ Number(row.batchManaged) === 1 ? '批次' : '不管控' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="采购价" width="110" align="right">
          <template #default="{ row }">{{ fmtMoney(row.purchasePrice) }}</template>
        </el-table-column>
        <el-table-column label="销售价" width="110" align="right">
          <template #default="{ row }">{{ fmtMoney(row.salePrice) }}</template>
        </el-table-column>
        <el-table-column label="状态" width="90" align="center">
          <template #default="{ row }">
            <el-tag :type="enableType(row.status)" effect="light" size="small">{{ enableLabel(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="150" fixed="right" align="center">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="openEdit(row)">编辑</el-button>
            <el-button link type="danger" size="small" @click="handleDelete(row)">删除</el-button>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty description="暂无商品数据" :image-size="90" />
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
      :title="form.id ? '编辑商品' : '新增商品'"
      width="820px"
      :close-on-click-modal="false"
      @closed="resetForm"
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="110px">
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="商品编码" prop="goodsCode">
              <el-input v-model="form.goodsCode" placeholder="如 G10001" maxlength="32" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="商品名称" prop="goodsName">
              <el-input v-model="form.goodsName" placeholder="如 65W 氮化镓充电器" maxlength="128" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="商品分类" prop="categoryId">
              <el-tree-select
                v-model="form.categoryId"
                :data="categoryTree"
                node-key="value"
                :props="{ label: 'label', children: 'children' }"
                check-strictly
                filterable
                default-expand-all
                placeholder="请选择分类"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="规格">
              <el-input v-model="form.spec" placeholder="如 65W/白色" maxlength="100" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="单位" prop="unit">
              <el-input v-model="form.unit" placeholder="如 个 / 箱" maxlength="16" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="条码">
              <el-input v-model="form.barcode" placeholder="条形码" maxlength="64" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="品牌">
              <el-input v-model="form.brand" placeholder="品牌" maxlength="64" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="保质期(天)">
              <el-input-number v-model="form.shelfLifeDays" :min="0" :max="3650" controls-position="right" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="安全库存下限" prop="safetyStockMin">
              <el-input-number v-model="form.safetyStockMin" :min="0" :precision="2" controls-position="right" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="安全库存上限" prop="safetyStockMax">
              <el-input-number v-model="form.safetyStockMax" :min="0" :precision="2" controls-position="right" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="采购价">
              <el-input-number v-model="form.purchasePrice" :min="0" :precision="2" controls-position="right" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="销售价">
              <el-input-number v-model="form.salePrice" :min="0" :precision="2" controls-position="right" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="批次管理">
              <el-switch v-model="form.batchManaged" :active-value="1" :inactive-value="0" active-text="管控" inactive-text="不管控" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="状态">
              <el-switch v-model="form.status" :active-value="1" :inactive-value="0" active-text="启用" inactive-text="停用" />
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="备注">
              <el-input v-model="form.remark" type="textarea" :rows="2" maxlength="500" show-word-limit />
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handleSubmit">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, Refresh, Plus } from '@element-plus/icons-vue'
import { goodsApi } from '@/api/wms'
import {
  cleanParams,
  dash,
  enableLabel,
  enableType,
  fetchCategoryTree,
  fmtMoney,
  fmtQty,
  pickDeepLink,
  queryId,
  queryText
} from '@/views/wms/components/common'

/**
 * AI 浮窗 / 外部链接跳进来的 query（契约）：
 * /base/goods?keyword=&categoryId=
 */
const DEEP_LINK_SPEC = {
  keyword: queryText,
  categoryId: queryId
}

const route = useRoute()

const loading = ref(false)
const list = ref([])
const total = ref(0)
const categoryTree = ref([])
const query = reactive({ pageNum: 1, pageSize: 10, keyword: '', categoryId: null, status: null })

async function loadList() {
  loading.value = true
  try {
    const data = await goodsApi.page(cleanParams(query))
    list.value = data?.list || []
    total.value = data?.total || 0
  } catch {
    // request 层已提示
  } finally {
    loading.value = false
  }
}

async function loadCategoryTree() {
  try {
    categoryTree.value = await fetchCategoryTree()
  } catch {
    categoryTree.value = []
  }
}

function handleSearch() {
  query.pageNum = 1
  loadList()
}

function handleReset() {
  query.keyword = ''
  query.categoryId = null
  query.status = null
  query.pageNum = 1
  loadList()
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
    goodsCode: '',
    goodsName: '',
    categoryId: null,
    spec: '',
    unit: '个',
    barcode: '',
    brand: '',
    safetyStockMin: 0,
    safetyStockMax: 0,
    shelfLifeDays: 0,
    batchManaged: 1,
    purchasePrice: 0,
    salePrice: 0,
    status: 1,
    remark: ''
  }
}

const rules = {
  goodsCode: [{ required: true, message: '请输入商品编码', trigger: 'blur' }],
  goodsName: [{ required: true, message: '请输入商品名称', trigger: 'blur' }],
  categoryId: [{ required: true, message: '请选择商品分类', trigger: 'change' }],
  unit: [{ required: true, message: '请输入单位', trigger: 'blur' }],
  safetyStockMin: [{ required: true, message: '请输入安全库存下限', trigger: 'blur' }],
  safetyStockMax: [{ required: true, message: '请输入安全库存上限', trigger: 'blur' }]
}

function resetForm() {
  Object.assign(form, emptyForm())
  formRef.value?.clearValidate()
}

function openCreate() {
  resetForm()
  if (query.categoryId) form.categoryId = query.categoryId
  dialogVisible.value = true
}

async function openEdit(row) {
  resetForm()
  dialogVisible.value = true
  try {
    const data = await goodsApi.detail(row.id)
    const item = data?.goods || data || {}
    Object.assign(form, {
      id: item.id ?? row.id,
      goodsCode: item.goodsCode || row.goodsCode || '',
      goodsName: item.goodsName || row.goodsName || '',
      categoryId: item.categoryId ?? row.categoryId,
      spec: item.spec || '',
      unit: item.unit || '个',
      barcode: item.barcode || '',
      brand: item.brand || '',
      safetyStockMin: item.safetyStockMin ?? 0,
      safetyStockMax: item.safetyStockMax ?? 0,
      shelfLifeDays: item.shelfLifeDays ?? 0,
      batchManaged: Number(item.batchManaged ?? 1),
      purchasePrice: item.purchasePrice ?? 0,
      salePrice: item.salePrice ?? 0,
      status: Number(item.status ?? 1),
      remark: item.remark || ''
    })
  } catch {
    dialogVisible.value = false
  }
}

async function handleSubmit() {
  if (!formRef.value) return
  try {
    await formRef.value.validate()
  } catch {
    return
  }
  if (Number(form.safetyStockMax) > 0 && Number(form.safetyStockMax) < Number(form.safetyStockMin)) {
    ElMessage.warning('安全库存上限不能小于下限')
    return
  }
  submitting.value = true
  const payload = {
    goodsCode: form.goodsCode,
    goodsName: form.goodsName,
    categoryId: form.categoryId,
    spec: form.spec,
    unit: form.unit,
    barcode: form.barcode,
    brand: form.brand,
    safetyStockMin: form.safetyStockMin,
    safetyStockMax: form.safetyStockMax,
    shelfLifeDays: form.shelfLifeDays,
    batchManaged: form.batchManaged,
    purchasePrice: form.purchasePrice,
    salePrice: form.salePrice,
    status: form.status,
    remark: form.remark
  }
  try {
    if (form.id) {
      await goodsApi.update({ id: form.id, ...payload })
      ElMessage.success('修改成功')
    } else {
      await goodsApi.save(payload)
      ElMessage.success('新增成功')
    }
    dialogVisible.value = false
    loadList()
  } catch {
    // request 层已提示
  } finally {
    submitting.value = false
  }
}

async function handleDelete(row) {
  try {
    await ElMessageBox.confirm(`确认删除商品「${row.goodsName}」吗？存在库存或单据引用时无法删除。`, '删除确认', {
      type: 'warning',
      confirmButtonText: '确定删除',
      cancelButtonText: '取消'
    })
  } catch {
    return
  }
  try {
    await goodsApi.remove(row.id)
    ElMessage.success('删除成功')
    if (list.value.length === 1 && query.pageNum > 1) query.pageNum -= 1
    loadList()
  } catch {
    // request 层已提示
  }
}

onMounted(async () => {
  // 深链：/base/goods?keyword=&categoryId= （onMounted 只跑一次，不 watch route.query）
  const deep = pickDeepLink(route.query, DEEP_LINK_SPEC)
  if (deep.keyword) query.keyword = deep.keyword
  // 分类树先加载好，el-tree-select 才能把 categoryId 显示成分类名（否则只是一个裸数字）
  await loadCategoryTree()
  if (deep.categoryId !== undefined) query.categoryId = deep.categoryId
  await loadList()
})
</script>

<style scoped>
.mono {
  font-family: Consolas, Monaco, 'Courier New', monospace;
}
</style>
