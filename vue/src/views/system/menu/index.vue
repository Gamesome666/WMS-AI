<template>
  <div class="page-container">
    <!-- 搜索区 -->
    <div class="wms-card p-4">
      <el-form :inline="true" :model="query" @submit.prevent>
        <el-form-item label="菜单名称">
          <el-input v-model="query.menuName" placeholder="菜单名称" clearable style="width: 180px" @keyup.enter="handleSearch" />
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="query.status" placeholder="全部" clearable style="width: 120px">
            <el-option label="正常" :value="1" />
            <el-option label="停用" :value="0" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :icon="Search" @click="handleSearch">查询</el-button>
          <el-button :icon="Refresh" @click="handleReset">重置</el-button>
        </el-form-item>
        <el-form-item class="ml-auto">
          <el-button type="primary" :icon="Plus" @click="openCreate(null)">新增菜单</el-button>
        </el-form-item>
      </el-form>
    </div>

    <!-- 表格区 -->
    <div class="wms-card p-4 mt-3">
      <el-table
        v-loading="loading"
        :data="tableData"
        border
        stripe
        row-key="menuId"
        :tree-props="{ children: 'children' }"
        default-expand-all
        class="w-full"
      >
        <el-table-column prop="menuName" label="菜单名称" min-width="200" show-overflow-tooltip />
        <el-table-column label="图标" width="70" align="center">
          <template #default="{ row }">
            <el-icon v-if="isKnownIcon(row.icon)" :size="16">
              <component :is="row.icon" />
            </el-icon>
            <span v-else class="text-gray-400">{{ dash(row.icon) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="类型" width="90" align="center">
          <template #default="{ row }">
            <el-tag :type="menuTypeTag(row.menuType)" effect="light" size="small">{{ menuTypeLabel(row.menuType) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="orderNum" label="排序" width="80" align="center" />
        <el-table-column prop="path" label="路由路径" min-width="150" show-overflow-tooltip>
          <template #default="{ row }">
            <span class="mono">{{ dash(row.path) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="component" label="组件路径" min-width="180" show-overflow-tooltip>
          <template #default="{ row }">
            <span class="mono">{{ dash(row.component) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="perms" label="权限标识" min-width="160" show-overflow-tooltip>
          <template #default="{ row }">
            <span class="mono">{{ dash(row.perms) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="显示" width="80" align="center">
          <template #default="{ row }">
            <el-tag :type="Number(row.visible) === 1 ? 'success' : 'info'" effect="plain" size="small">
              {{ Number(row.visible) === 1 ? '显示' : '隐藏' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="80" align="center">
          <template #default="{ row }">
            <el-tag :type="enableType(row.status)" effect="light" size="small">{{ enableLabel(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="200" fixed="right" align="center">
          <template #default="{ row }">
            <el-button
              v-if="row.menuType !== 'F'"
              link
              type="primary"
              size="small"
              @click="openCreate(row)"
            >
              新增下级
            </el-button>
            <el-button link type="warning" size="small" @click="openEdit(row)">编辑</el-button>
            <el-button link type="danger" size="small" @click="handleDelete(row)">删除</el-button>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty description="暂无菜单数据" :image-size="90" />
        </template>
      </el-table>
    </div>

    <!-- 新增 / 编辑 -->
    <el-dialog
      v-model="dialogVisible"
      :title="form.menuId ? '编辑菜单' : '新增菜单'"
      width="720px"
      :close-on-click-modal="false"
      @closed="resetForm"
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="100px">
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="上级菜单" prop="parentId">
              <el-tree-select
                v-model="form.parentId"
                :data="treeSelectData"
                node-key="value"
                :props="{ label: 'label', children: 'children' }"
                check-strictly
                filterable
                default-expand-all
                placeholder="请选择上级菜单"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="菜单类型" prop="menuType">
              <el-radio-group v-model="form.menuType">
                <el-radio-button v-for="mt in MENU_TYPES" :key="mt.value" :value="mt.value">{{ mt.label }}</el-radio-button>
              </el-radio-group>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="菜单名称" prop="menuName">
              <el-input v-model="form.menuName" placeholder="显示名称" maxlength="50" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="排序" prop="orderNum">
              <el-input-number v-model="form.orderNum" :min="0" :max="9999" controls-position="right" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col v-if="form.menuType !== 'F'" :span="12">
            <el-form-item label="路由路径" prop="path">
              <el-input v-model="form.path" placeholder="目录用 /xxx，菜单用相对路径" maxlength="200" />
            </el-form-item>
          </el-col>
          <el-col v-if="form.menuType === 'C'" :span="12">
            <el-form-item label="组件路径" prop="component">
              <el-input v-model="form.component" placeholder="如 system/user/index" maxlength="255" />
            </el-form-item>
          </el-col>
          <el-col v-else-if="form.menuType === 'M'" :span="12">
            <el-form-item label="组件路径">
              <el-input v-model="form.component" placeholder="目录固定 Layout" maxlength="255" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="权限标识" prop="perms">
              <el-input v-model="form.perms" placeholder="如 system:user:list" maxlength="100" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="图标">
              <el-select
                v-model="form.icon"
                filterable
                allow-create
                clearable
                default-first-option
                placeholder="选择或输入图标名"
                style="width: 100%"
              >
                <el-option v-for="name in COMMON_ICONS" :key="name" :label="name" :value="name">
                  <span class="flex items-center gap-2">
                    <el-icon><component :is="name" /></el-icon>
                    <span>{{ name }}</span>
                  </span>
                </el-option>
              </el-select>
            </el-form-item>
          </el-col>
          <el-col v-if="form.menuType === 'M'" :span="12">
            <el-form-item label="重定向">
              <el-input v-model="form.redirect" placeholder="如 /system/user" maxlength="255" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="显示状态">
              <el-switch v-model="form.visible" :active-value="1" :inactive-value="0" active-text="显示" inactive-text="隐藏" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="菜单状态">
              <el-switch v-model="form.status" :active-value="1" :inactive-value="0" active-text="正常" inactive-text="停用" />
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
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, Refresh, Plus } from '@element-plus/icons-vue'
import { menuApi } from '@/api/system'
import {
  dash,
  enableLabel,
  enableType,
  MENU_TYPES,
  COMMON_ICONS,
  dictLabel,
  dictType,
  buildTree
} from '@/views/wms/components/common'

const loading = ref(false)
const menuTree = ref([])
const query = reactive({ menuName: '', status: null })

/* ------------------------------------------------------------ 列表 */
function sortTree(nodes) {
  return [...(nodes || [])]
    .sort((a, b) => Number(a.orderNum ?? 0) - Number(b.orderNum ?? 0))
    .map((node) => ({ ...node, children: sortTree(node.children) }))
}

async function loadTree() {
  loading.value = true
  try {
    const data = (await menuApi.tree()) || []
    // 后端若返回扁平列表也能兜住
    const tree = data.some((it) => it.children) ? data : buildTree(data.map((it) => ({ ...it, parentId: it.parentId ?? 0 })))
    menuTree.value = sortTree(tree)
  } catch {
    menuTree.value = []
  } finally {
    loading.value = false
  }
}

const tableData = computed(() => filterTree(menuTree.value))

function filterTree(nodes) {
  const keyword = (query.menuName || '').trim().toLowerCase()
  const status = query.status
  const walk = (list) => {
    const out = []
    ;(list || []).forEach((node) => {
      const children = walk(node.children)
      const nameHit = !keyword || String(node.menuName || '').toLowerCase().includes(keyword)
      const statusHit = status === null || status === undefined || Number(node.status) === Number(status)
      if ((nameHit && statusHit) || children.length) {
        out.push({ ...node, children })
      }
    })
    return out
  }
  return walk(nodes)
}

const treeSelectData = computed(() => [
  {
    value: 0,
    label: '主目录（顶级）',
    children: toSelectNodes(menuTree.value)
  }
])

function toSelectNodes(nodes) {
  return (nodes || []).map((node) => ({
    value: node.menuId,
    label: node.menuName,
    children: toSelectNodes(node.children)
  }))
}

function handleSearch() {
  // 树形结构在前端过滤，无需请求
  if (query.menuName || query.status !== null) {
    ElMessage.success(`已筛选 ${countNodes(tableData.value)} 个节点`)
  }
}

function countNodes(nodes) {
  return (nodes || []).reduce((sum, node) => sum + 1 + countNodes(node.children), 0)
}

function handleReset() {
  query.menuName = ''
  query.status = null
}

function menuTypeLabel(value) {
  return dictLabel(MENU_TYPES, value)
}

function menuTypeTag(value) {
  return dictType(MENU_TYPES, value)
}

function isKnownIcon(name) {
  return !!name && name !== '#' && COMMON_ICONS.includes(name)
}

/* ------------------------------------------------------------ 表单 */
const dialogVisible = ref(false)
const submitting = ref(false)
const formRef = ref(null)
const form = reactive(emptyForm())

function emptyForm() {
  return {
    menuId: null,
    menuName: '',
    parentId: 0,
    orderNum: 0,
    path: '',
    component: '',
    menuType: 'C',
    visible: 1,
    status: 1,
    perms: '',
    icon: '',
    redirect: ''
  }
}

const rules = {
  menuName: [{ required: true, message: '请输入菜单名称', trigger: 'blur' }],
  parentId: [{ required: true, message: '请选择上级菜单', trigger: 'change' }],
  menuType: [{ required: true, message: '请选择菜单类型', trigger: 'change' }],
  orderNum: [{ required: true, message: '请输入排序', trigger: 'blur' }]
}

function resetForm() {
  Object.assign(form, emptyForm())
  formRef.value?.clearValidate()
}

function openCreate(parentRow) {
  resetForm()
  if (parentRow) {
    form.parentId = parentRow.menuId
    form.menuType = parentRow.menuType === 'M' ? 'C' : 'F'
  }
  dialogVisible.value = true
}

async function openEdit(row) {
  resetForm()
  dialogVisible.value = true
  try {
    const data = await menuApi.detail(row.menuId)
    const menu = data?.menu || data || {}
    Object.assign(form, {
      menuId: menu.menuId ?? row.menuId,
      menuName: menu.menuName || row.menuName,
      parentId: menu.parentId ?? row.parentId ?? 0,
      orderNum: menu.orderNum ?? 0,
      path: menu.path || '',
      component: menu.component || '',
      menuType: menu.menuType || 'C',
      visible: Number(menu.visible ?? 1),
      status: Number(menu.status ?? 1),
      perms: menu.perms || '',
      icon: menu.icon || '',
      redirect: menu.redirect || ''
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
  if (form.menuType === 'C' && !form.component) {
    ElMessage.warning('菜单类型必须填写组件路径')
    return
  }
  if (form.menuType === 'C' && !form.path) {
    ElMessage.warning('菜单类型必须填写路由路径')
    return
  }
  submitting.value = true
  const payload = {
    menuName: form.menuName,
    parentId: Number(form.parentId) || 0,
    orderNum: form.orderNum,
    path: form.path,
    component: form.menuType === 'M' ? form.component || 'Layout' : form.component || null,
    menuType: form.menuType,
    visible: form.visible,
    status: form.status,
    perms: form.perms || null,
    icon: form.icon || null,
    redirect: form.redirect || null
  }
  try {
    if (form.menuId) {
      await menuApi.update({ menuId: form.menuId, ...payload })
      ElMessage.success('修改成功')
    } else {
      await menuApi.save(payload)
      ElMessage.success('新增成功')
    }
    dialogVisible.value = false
    loadTree()
  } catch {
    // request 层已提示
  } finally {
    submitting.value = false
  }
}

async function handleDelete(row) {
  try {
    await ElMessageBox.confirm(`确认删除菜单「${row.menuName}」吗？存在子菜单时无法删除。`, '删除确认', {
      type: 'warning',
      confirmButtonText: '确定删除',
      cancelButtonText: '取消'
    })
  } catch {
    return
  }
  try {
    await menuApi.remove(row.menuId)
    ElMessage.success('删除成功')
    loadTree()
  } catch {
    // request 层已提示
  }
}

onMounted(() => {
  loadTree()
})
</script>

<style scoped>
.mono {
  font-family: Consolas, Monaco, 'Courier New', monospace;
}
</style>
