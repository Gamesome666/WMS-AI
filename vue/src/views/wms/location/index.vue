<template>
  <div class="page-container">
    <!-- 搜索区 -->
    <div class="wms-card p-4">
      <el-form :inline="true" :model="query" @submit.prevent>
        <el-form-item label="仓库">
          <el-select
            v-model="query.warehouseId"
            placeholder="全部仓库"
            clearable
            filterable
            style="width: 170px"
            @change="handleQueryWarehouseChange"
          >
            <el-option v-for="w in warehouses" :key="w.id" :label="`${w.warehouseCode} ${w.warehouseName}`" :value="w.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="库区">
          <el-select v-model="query.areaId" placeholder="全部库区" clearable filterable style="width: 170px">
            <el-option v-for="a in queryAreas" :key="a.id" :label="`${a.areaCode} ${a.areaName}`" :value="a.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="编码/名称">
          <el-input v-model="query.keyword" placeholder="库位编码或名称" clearable style="width: 170px" @keyup.enter="handleSearch" />
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="query.status" placeholder="全部" clearable style="width: 110px">
            <el-option label="可用" :value="1" />
            <el-option label="禁用" :value="0" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :icon="Search" @click="handleSearch">查询</el-button>
          <el-button :icon="Refresh" @click="handleReset">重置</el-button>
        </el-form-item>
        <el-form-item class="ml-auto">
          <el-button type="primary" :icon="Plus" @click="openCreate">新增库位</el-button>
        </el-form-item>
      </el-form>
    </div>

    <!-- 表格区 -->
    <div class="wms-card p-4 mt-3">
      <el-table v-loading="loading" :data="list" border stripe row-key="id" class="w-full">
        <el-table-column prop="locationCode" label="库位编码" width="140">
          <template #default="{ row }">
            <span class="mono">{{ row.locationCode }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="locationName" label="库位名称" min-width="150" show-overflow-tooltip />
        <el-table-column prop="warehouseName" label="所属仓库" min-width="130" show-overflow-tooltip>
          <template #default="{ row }">{{ dash(row.warehouseName) }}</template>
        </el-table-column>
        <el-table-column prop="areaName" label="所属库区" min-width="150" show-overflow-tooltip>
          <template #default="{ row }">{{ dash(row.areaName) }}</template>
        </el-table-column>
        <el-table-column label="类型" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="dictType(LOCATION_TYPES, row.locationType)" effect="light" size="small">
              {{ dictLabel(LOCATION_TYPES, row.locationType) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="容量" width="110" align="right">
          <template #default="{ row }">{{ fmtQty(row.maxCapacity) }}</template>
        </el-table-column>
        <el-table-column label="状态" width="90" align="center">
          <template #default="{ row }">
            <el-tag :type="enableType(row.status)" effect="light" size="small">{{ enableLabel(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="createTime" label="创建时间" width="170" align="center">
          <template #default="{ row }">{{ dash(row.createTime) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="150" fixed="right" align="center">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="openEdit(row)">编辑</el-button>
            <el-button link type="danger" size="small" @click="handleDelete(row)">删除</el-button>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty description="暂无库位数据" :image-size="90" />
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
      :title="form.id ? '编辑库位' : '新增库位'"
      width="620px"
      :close-on-click-modal="false"
      @closed="resetForm"
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="90px">
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="所属仓库" prop="warehouseId">
              <el-select
                v-model="form.warehouseId"
                placeholder="请选择仓库"
                filterable
                style="width: 100%"
                @change="handleFormWarehouseChange"
              >
                <el-option v-for="w in warehouses" :key="w.id" :label="`${w.warehouseCode} ${w.warehouseName}`" :value="w.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="所属库区" prop="areaId">
              <el-select
                v-model="form.areaId"
                :disabled="!form.warehouseId"
                :placeholder="form.warehouseId ? '请选择库区' : '请先选仓库'"
                filterable
                style="width: 100%"
              >
                <el-option v-for="a in formAreas" :key="a.id" :label="`${a.areaCode} ${a.areaName}`" :value="a.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="库位编码" prop="locationCode">
              <el-input v-model="form.locationCode" placeholder="如 A-01-01" maxlength="32" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="库位名称" prop="locationName">
              <el-input v-model="form.locationName" placeholder="如 A区1排1层" maxlength="64" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="库位类型" prop="locationType">
              <el-select v-model="form.locationType" style="width: 100%">
                <el-option v-for="t in LOCATION_TYPES" :key="t.value" :label="t.label" :value="t.value" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="容量上限">
              <el-input-number v-model="form.maxCapacity" :min="0" :precision="2" :step="100" controls-position="right" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="状态">
              <el-switch v-model="form.status" :active-value="1" :inactive-value="0" active-text="可用" inactive-text="禁用" />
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
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, Refresh, Plus } from '@element-plus/icons-vue'
import { locationApi, warehouseApi } from '@/api/wms'
import {
  LOCATION_TYPES,
  cleanParams,
  dash,
  dictLabel,
  dictType,
  enableLabel,
  enableType,
  fetchAreaOptions,
  fmtQty
} from '@/views/wms/components/common'

const loading = ref(false)
const list = ref([])
const total = ref(0)
const warehouses = ref([])
const queryAreas = ref([])
const formAreas = ref([])
const query = reactive({ pageNum: 1, pageSize: 10, warehouseId: null, areaId: null, keyword: '', status: null })

async function loadList() {
  loading.value = true
  try {
    const data = await locationApi.page(cleanParams(query))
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

async function handleQueryWarehouseChange(warehouseId) {
  query.areaId = null
  queryAreas.value = []
  if (!warehouseId) return
  try {
    queryAreas.value = await fetchAreaOptions(warehouseId)
  } catch {
    queryAreas.value = []
  }
}

async function handleFormWarehouseChange(warehouseId) {
  form.areaId = null
  formAreas.value = []
  if (!warehouseId) return
  try {
    formAreas.value = await fetchAreaOptions(warehouseId)
  } catch {
    formAreas.value = []
  }
}

function handleSearch() {
  query.pageNum = 1
  loadList()
}

function handleReset() {
  query.warehouseId = null
  query.areaId = null
  query.keyword = ''
  query.status = null
  queryAreas.value = []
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
    warehouseId: null,
    areaId: null,
    locationCode: '',
    locationName: '',
    locationType: 'shelf',
    maxCapacity: 0,
    status: 1,
    remark: ''
  }
}

const rules = {
  warehouseId: [{ required: true, message: '请选择所属仓库', trigger: 'change' }],
  areaId: [{ required: true, message: '请选择所属库区', trigger: 'change' }],
  locationCode: [{ required: true, message: '请输入库位编码', trigger: 'blur' }],
  locationName: [{ required: true, message: '请输入库位名称', trigger: 'blur' }],
  locationType: [{ required: true, message: '请选择库位类型', trigger: 'change' }]
}

function resetForm() {
  Object.assign(form, emptyForm())
  formAreas.value = []
  formRef.value?.clearValidate()
}

function openCreate() {
  resetForm()
  if (query.warehouseId) {
    form.warehouseId = query.warehouseId
    handleFormWarehouseChange(query.warehouseId)
  }
  dialogVisible.value = true
}

async function openEdit(row) {
  resetForm()
  dialogVisible.value = true
  try {
    const data = await locationApi.detail(row.id)
    const item = data?.location || data || {}
    Object.assign(form, {
      id: item.id ?? row.id,
      warehouseId: item.warehouseId ?? row.warehouseId,
      areaId: item.areaId ?? row.areaId,
      locationCode: item.locationCode || row.locationCode || '',
      locationName: item.locationName || row.locationName || '',
      locationType: item.locationType || 'shelf',
      maxCapacity: item.maxCapacity ?? 0,
      status: Number(item.status ?? 1),
      remark: item.remark || ''
    })
    if (form.warehouseId) {
      formAreas.value = await fetchAreaOptions(form.warehouseId)
    }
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
  submitting.value = true
  const payload = {
    warehouseId: form.warehouseId,
    areaId: form.areaId,
    locationCode: form.locationCode,
    locationName: form.locationName,
    locationType: form.locationType,
    maxCapacity: form.maxCapacity,
    status: form.status,
    remark: form.remark
  }
  try {
    if (form.id) {
      await locationApi.update({ id: form.id, ...payload })
      ElMessage.success('修改成功')
    } else {
      await locationApi.save(payload)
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
    await ElMessageBox.confirm(`确认删除库位「${row.locationCode}」吗？存在库存时无法删除。`, '删除确认', {
      type: 'warning',
      confirmButtonText: '确定删除',
      cancelButtonText: '取消'
    })
  } catch {
    return
  }
  try {
    await locationApi.remove(row.id)
    ElMessage.success('删除成功')
    if (list.value.length === 1 && query.pageNum > 1) query.pageNum -= 1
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
