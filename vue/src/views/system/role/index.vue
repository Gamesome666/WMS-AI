<template>
  <div class="page-container">
    <!-- 搜索区 -->
    <div class="wms-card p-4">
      <el-form :inline="true" :model="query" @submit.prevent>
        <el-form-item label="角色名称">
          <el-input v-model="query.roleName" placeholder="角色名称" clearable style="width: 180px" @keyup.enter="handleSearch" />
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
          <el-button type="primary" :icon="Plus" @click="openCreate">新增角色</el-button>
        </el-form-item>
      </el-form>
    </div>

    <!-- 表格区 -->
    <div class="wms-card p-4 mt-3">
      <el-table v-loading="loading" :data="list" border stripe row-key="roleId" class="w-full">
        <el-table-column prop="roleName" label="角色名称" min-width="150" show-overflow-tooltip />
        <el-table-column prop="roleKey" label="角色标识" min-width="150">
          <template #default="{ row }">
            <span class="mono">{{ row.roleKey }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="roleSort" label="排序" width="90" align="center" />
        <el-table-column label="状态" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="enableType(row.status)" effect="light" size="small">{{ enableLabel(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="remark" label="备注" min-width="200" show-overflow-tooltip>
          <template #default="{ row }">{{ dash(row.remark) }}</template>
        </el-table-column>
        <el-table-column prop="createTime" label="创建时间" width="170" align="center">
          <template #default="{ row }">{{ dash(row.createTime) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="240" fixed="right" align="center">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="openEdit(row)">编辑</el-button>
            <el-button link type="success" size="small" @click="openMenuDialog(row)">分配菜单</el-button>
            <el-button link type="danger" size="small" :disabled="row.roleKey === 'admin'" @click="handleDelete(row)">
              删除
            </el-button>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty description="暂无角色数据" :image-size="90" />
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
      :title="form.roleId ? '编辑角色' : '新增角色'"
      width="520px"
      :close-on-click-modal="false"
      @closed="resetForm"
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="90px">
        <el-form-item label="角色名称" prop="roleName">
          <el-input v-model="form.roleName" placeholder="如：仓库管理员" maxlength="50" />
        </el-form-item>
        <el-form-item label="角色标识" prop="roleKey">
          <el-input v-model="form.roleKey" placeholder="如：keeper" maxlength="50" />
        </el-form-item>
        <el-form-item label="排序" prop="roleSort">
          <el-input-number v-model="form.roleSort" :min="0" :max="9999" controls-position="right" />
        </el-form-item>
        <el-form-item label="状态">
          <el-switch v-model="form.status" :active-value="1" :inactive-value="0" active-text="正常" inactive-text="停用" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" type="textarea" :rows="3" maxlength="500" show-word-limit />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handleSubmit">确定</el-button>
      </template>
    </el-dialog>

    <!-- 分配菜单 -->
    <el-dialog v-model="menuVisible" title="分配菜单权限" width="560px" :close-on-click-modal="false">
      <div class="mb-2 flex items-center justify-between">
        <span class="text-sm text-gray-500">角色：{{ currentRole.roleName }}</span>
        <div class="flex gap-2">
          <el-button size="small" @click="toggleExpandAll">{{ expandAll ? '收起' : '展开' }}</el-button>
          <el-button size="small" @click="toggleCheckAll">{{ allChecked ? '取消全选' : '全选' }}</el-button>
        </div>
      </div>
      <div class="menu-tree-box" v-loading="menuLoading">
        <el-tree
          ref="treeRef"
          :data="menuTree"
          show-checkbox
          node-key="menuId"
          :props="treeProps"
          :default-expand-all="expandAll"
          :check-strictly="false"
          empty-text="暂无菜单数据"
          @check="onTreeCheck"
        >
          <template #default="{ data }">
            <span class="flex items-center gap-2">
              <span>{{ data.menuName }}</span>
              <el-tag size="small" :type="menuTypeTag(data.menuType)" effect="plain">{{ menuTypeLabel(data.menuType) }}</el-tag>
              <span v-if="data.perms" class="text-xs text-gray-400">{{ data.perms }}</span>
            </span>
          </template>
        </el-tree>
      </div>
      <template #footer>
        <el-button @click="menuVisible = false">取消</el-button>
        <el-button type="primary" :loading="menuSubmitting" @click="submitMenus">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, nextTick } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, Refresh, Plus } from '@element-plus/icons-vue'
import { roleApi, menuApi } from '@/api/system'
import { cleanParams, dash, enableLabel, enableType, MENU_TYPES, dictLabel, dictType } from '@/views/wms/components/common'

const loading = ref(false)
const list = ref([])
const total = ref(0)
const query = reactive({ pageNum: 1, pageSize: 10, roleName: '', status: null })

/* ------------------------------------------------------------ 列表 */
async function loadList() {
  loading.value = true
  try {
    const data = await roleApi.page(cleanParams(query))
    list.value = data?.list || []
    total.value = data?.total || 0
  } catch {
    // request 层已提示
  } finally {
    loading.value = false
  }
}

function handleSearch() {
  query.pageNum = 1
  loadList()
}

function handleReset() {
  query.roleName = ''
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
  return { roleId: null, roleName: '', roleKey: '', roleSort: 0, status: 1, remark: '' }
}

const rules = {
  roleName: [{ required: true, message: '请输入角色名称', trigger: 'blur' }],
  roleKey: [
    { required: true, message: '请输入角色标识', trigger: 'blur' },
    { pattern: /^[a-zA-Z][a-zA-Z0-9_]*$/, message: '以字母开头，可含字母/数字/下划线', trigger: 'blur' }
  ],
  roleSort: [{ required: true, message: '请输入排序', trigger: 'blur' }]
}

function resetForm() {
  Object.assign(form, emptyForm())
  formRef.value?.clearValidate()
}

function openCreate() {
  resetForm()
  dialogVisible.value = true
}

async function openEdit(row) {
  resetForm()
  dialogVisible.value = true
  try {
    const data = await roleApi.detail(row.roleId)
    const role = data?.role || data || {}
    Object.assign(form, {
      roleId: role.roleId ?? row.roleId,
      roleName: role.roleName || row.roleName,
      roleKey: role.roleKey || row.roleKey,
      roleSort: role.roleSort ?? 0,
      status: role.status ?? 1,
      remark: role.remark || ''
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
  submitting.value = true
  const payload = {
    roleName: form.roleName,
    roleKey: form.roleKey,
    roleSort: form.roleSort,
    status: form.status,
    remark: form.remark
  }
  try {
    if (form.roleId) {
      await roleApi.update({ roleId: form.roleId, ...payload })
      ElMessage.success('修改成功')
    } else {
      await roleApi.save(payload)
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
    await ElMessageBox.confirm(`确认删除角色「${row.roleName}」吗？`, '删除确认', {
      type: 'warning',
      confirmButtonText: '确定删除',
      cancelButtonText: '取消'
    })
  } catch {
    return
  }
  try {
    await roleApi.remove(row.roleId)
    ElMessage.success('删除成功')
    if (list.value.length === 1 && query.pageNum > 1) query.pageNum -= 1
    loadList()
  } catch {
    // request 层已提示
  }
}

/* ------------------------------------------------------------ 分配菜单 */
const menuVisible = ref(false)
const menuLoading = ref(false)
const menuSubmitting = ref(false)
const menuTree = ref([])
const treeRef = ref(null)
const expandAll = ref(true)
const checkedCount = ref(0)
const currentRole = reactive({ roleId: null, roleName: '' })
const treeProps = { label: 'menuName', children: 'children' }

const allLeafIds = computed(() => {
  const ids = []
  const walk = (nodes) => {
    ;(nodes || []).forEach((node) => {
      if (node.children && node.children.length) walk(node.children)
      else ids.push(node.menuId)
    })
  }
  walk(menuTree.value)
  return ids
})

const allChecked = computed(
  () => allLeafIds.value.length > 0 && checkedCount.value >= allLeafIds.value.length
)

function onTreeCheck() {
  checkedCount.value = (treeRef.value?.getCheckedKeys(false) || []).length
}

function menuTypeLabel(value) {
  return dictLabel(MENU_TYPES, value)
}

function menuTypeTag(value) {
  return dictType(MENU_TYPES, value)
}

async function loadMenuTree() {
  if (menuTree.value.length) return
  menuLoading.value = true
  try {
    menuTree.value = (await menuApi.tree()) || []
  } catch {
    menuTree.value = []
  } finally {
    menuLoading.value = false
  }
}

function collectLeaves(nodes, out) {
  ;(nodes || []).forEach((node) => {
    if (node.children && node.children.length) collectLeaves(node.children, out)
    else out.add(node.menuId)
  })
}

async function openMenuDialog(row) {
  currentRole.roleId = row.roleId
  currentRole.roleName = row.roleName
  menuVisible.value = true
  await loadMenuTree()
  menuLoading.value = true
  try {
    const ids = (await roleApi.menuIds(row.roleId)) || []
    await nextTick()
    // 只回显叶子节点，父节点由 el-tree 自动半选，避免勾父级连带全选子级
    const leafIds = new Set()
    collectLeaves(menuTree.value, leafIds)
    treeRef.value?.setCheckedKeys(ids.filter((id) => leafIds.has(id)), false)
    onTreeCheck()
  } catch {
    // request 层已提示
  } finally {
    menuLoading.value = false
  }
}

function toggleExpandAll() {
  expandAll.value = !expandAll.value
  const nodesMap = treeRef.value?.store?.nodesMap || {}
  Object.values(nodesMap).forEach((node) => {
    if (typeof node.expand !== 'function') return
    if (expandAll.value) node.expand()
    else node.collapse()
  })
}

function toggleCheckAll() {
  if (allChecked.value) {
    treeRef.value?.setCheckedKeys([], false)
  } else {
    treeRef.value?.setCheckedKeys(allLeafIds.value, false)
  }
  onTreeCheck()
}

async function submitMenus() {
  const checked = treeRef.value?.getCheckedKeys(false) || []
  const halfChecked = treeRef.value?.getHalfCheckedKeys() || []
  const menuIds = Array.from(new Set([...checked, ...halfChecked]))
  menuSubmitting.value = true
  try {
    await roleApi.saveMenus(currentRole.roleId, menuIds)
    ElMessage.success('菜单权限已保存')
    menuVisible.value = false
  } catch {
    // request 层已提示
  } finally {
    menuSubmitting.value = false
  }
}

onMounted(() => {
  loadList()
})
</script>

<style scoped>
.mono {
  font-family: Consolas, Monaco, 'Courier New', monospace;
}
.menu-tree-box {
  max-height: 460px;
  overflow: auto;
  border: 1px solid #ebeef5;
  border-radius: 6px;
  padding: 8px;
}
</style>
