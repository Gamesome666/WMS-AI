<template>
  <div class="page-container">
    <!-- 搜索区 -->
    <div class="wms-card p-4">
      <el-form :inline="true" :model="query" @submit.prevent>
        <el-form-item label="编码/名称">
          <el-input v-model="query.keyword" placeholder="分类编码或名称" clearable style="width: 200px" @keyup.enter="handleSearch" />
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="query.status" placeholder="全部" clearable style="width: 120px">
            <el-option label="启用" :value="1" />
            <el-option label="停用" :value="0" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :icon="Search" @click="handleSearch">查询</el-button>
          <el-button :icon="Refresh" @click="handleReset">重置</el-button>
        </el-form-item>
        <el-form-item class="ml-auto">
          <el-button type="primary" :icon="Plus" @click="openCreate(null)">新增分类</el-button>
        </el-form-item>
      </el-form>
    </div>

    <!-- 表格区 -->
    <div class="wms-card p-4 mt-3">
      <el-table
        v-loading="loading"
        :data="treeData"
        border
        stripe
        row-key="id"
        :tree-props="{ children: 'children' }"
        default-expand-all
        class="w-full"
      >
        <el-table-column prop="categoryName" label="分类名称" min-width="220" show-overflow-tooltip />
        <el-table-column prop="categoryCode" label="分类编码" width="160">
          <template #default="{ row }">
            <span class="mono">{{ row.categoryCode }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="orderNum" label="排序" width="90" align="center" />
        <el-table-column label="状态" width="90" align="center">
          <template #default="{ row }">
            <el-tag :type="enableType(row.status)" effect="light" size="small">{{ enableLabel(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="remark" label="备注" min-width="180" show-overflow-tooltip>
          <template #default="{ row }">{{ dash(row.remark) }}</template>
        </el-table-column>
        <el-table-column prop="createTime" label="创建时间" width="170" align="center">
          <template #default="{ row }">{{ dash(row.createTime) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="190" fixed="right" align="center">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="openCreate(row)">新增下级</el-button>
            <el-button link type="warning" size="small" @click="openEdit(row)">编辑</el-button>
            <el-button link type="danger" size="small" @click="handleDelete(row)">删除</el-button>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty description="暂无分类数据" :image-size="90" />
        </template>
      </el-table>
    </div>

    <!-- 新增 / 编辑 -->
    <el-dialog
      v-model="dialogVisible"
      :title="form.id ? '编辑分类' : '新增分类'"
      width="580px"
      :close-on-click-modal="false"
      @closed="resetForm"
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="90px">
        <el-form-item label="上级分类" prop="parentId">
          <el-tree-select
            v-model="form.parentId"
            :data="treeSelectData"
            node-key="value"
            :props="{ label: 'label', children: 'children' }"
            check-strictly
            filterable
            default-expand-all
            placeholder="请选择上级分类"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="分类编码" prop="categoryCode">
          <el-input v-model="form.categoryCode" placeholder="如 C001" maxlength="32" />
        </el-form-item>
        <el-form-item label="分类名称" prop="categoryName">
          <el-input v-model="form.categoryName" placeholder="如 充电设备" maxlength="64" />
        </el-form-item>
        <el-form-item label="排序" prop="orderNum">
          <el-input-number v-model="form.orderNum" :min="0" :max="9999" controls-position="right" />
        </el-form-item>
        <el-form-item label="状态">
          <el-switch v-model="form.status" :active-value="1" :inactive-value="0" active-text="启用" inactive-text="停用" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" type="textarea" :rows="2" maxlength="500" show-word-limit />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handleSubmit">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, Refresh, Plus } from '@element-plus/icons-vue'
import { categoryApi } from '@/api/wms'
import { buildTree, cleanParams, dash, enableLabel, enableType, num } from '@/views/wms/components/common'

const loading = ref(false)
const flatList = ref([])
const route = useRoute()
const query = reactive({ keyword: '', status: null })

const treeData = computed(() => buildTree(flatList.value, { idKey: 'id', parentKey: 'parentId' }))

const treeSelectData = computed(() => [
  { value: 0, label: '顶级分类（无父级）', children: toSelectNodes(treeData.value) }
])

function toSelectNodes(nodes) {
  return (nodes || []).map((node) => ({
    value: node.id,
    label: node.categoryName,
    children: toSelectNodes(node.children)
  }))
}

async function loadList() {
  loading.value = true
  try {
    // 后端 pageSize 上限 500，分类是树形表格，必须取全量后前端建树，故按页循环
    const params = cleanParams(query)
    const rows = []
    for (let page = 1; page <= 20; page += 1) {
      const data = await categoryApi.page({ ...params, pageNum: page, pageSize: 500 })
      const list = data?.list || []
      rows.push(...list)
      if (!list.length || rows.length >= num(data?.total)) break
    }
    flatList.value = rows
  } catch {
    flatList.value = []
  } finally {
    loading.value = false
  }
}

function handleSearch() {
  loadList()
}

function handleReset() {
  query.keyword = ''
  query.status = null
  loadList()
}

/* ------------------------------------------------------------ 表单 */
const dialogVisible = ref(false)
const submitting = ref(false)
const formRef = ref(null)
const form = reactive(emptyForm())

function emptyForm() {
  return { id: null, parentId: 0, categoryCode: '', categoryName: '', orderNum: 0, status: 1, remark: '' }
}

const rules = {
  parentId: [{ required: true, message: '请选择上级分类', trigger: 'change' }],
  categoryCode: [{ required: true, message: '请输入分类编码', trigger: 'blur' }],
  categoryName: [{ required: true, message: '请输入分类名称', trigger: 'blur' }]
}

function resetForm() {
  Object.assign(form, emptyForm())
  formRef.value?.clearValidate()
}

function openCreate(parentRow) {
  resetForm()
  if (parentRow) form.parentId = parentRow.id
  dialogVisible.value = true
}

async function openEdit(row) {
  resetForm()
  dialogVisible.value = true
  try {
    const data = await categoryApi.detail(row.id)
    const item = data?.category || data || {}
    Object.assign(form, {
      id: item.id ?? row.id,
      parentId: item.parentId ?? row.parentId ?? 0,
      categoryCode: item.categoryCode || row.categoryCode || '',
      categoryName: item.categoryName || row.categoryName || '',
      orderNum: item.orderNum ?? 0,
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
  if (form.id && Number(form.parentId) === Number(form.id)) {
    ElMessage.warning('上级分类不能是自己')
    return
  }
  submitting.value = true
  const payload = {
    parentId: Number(form.parentId) || 0,
    categoryCode: form.categoryCode,
    categoryName: form.categoryName,
    orderNum: form.orderNum,
    status: form.status,
    remark: form.remark
  }
  try {
    if (form.id) {
      await categoryApi.update({ id: form.id, ...payload })
      ElMessage.success('修改成功')
    } else {
      await categoryApi.save(payload)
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
    await ElMessageBox.confirm(`确认删除分类「${row.categoryName}」吗？存在子分类或商品引用时无法删除。`, '删除确认', {
      type: 'warning',
      confirmButtonText: '确定删除',
      cancelButtonText: '取消'
    })
  } catch {
    return
  }
  try {
    await categoryApi.remove(row.id)
    ElMessage.success('删除成功')
    loadList()
  } catch {
    // request 层已提示
  }
}

onMounted(() => {
  // 支持 AI 引用跳转：/base/category?keyword=c00103 打开即按编码/名称过滤
  const kw = route.query.keyword
  if (typeof kw === 'string' && kw.trim()) {
    query.keyword = kw.trim()
  }
  loadList()
})
</script>

<style scoped>
.mono {
  font-family: Consolas, Monaco, 'Courier New', monospace;
}
</style>
