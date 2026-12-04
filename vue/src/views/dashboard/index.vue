<template>
  <div class="dashboard">
    <PageHeader title="数据看板" subtitle="库存、单据与 AI 协同的实时运营视图">
      <template #actions>
        <el-button :loading="loading" @click="loadAll">
          <el-icon><Refresh /></el-icon>
          <span>刷新</span>
        </el-button>
        <el-button type="primary" @click="goTo(['agent/chat'], ['/agent/chat'], 'AI 助手')">
          <el-icon><Cpu /></el-icon>
          <span>AI 仓储助手</span>
        </el-button>
      </template>
    </PageHeader>

    <!-- 指标卡 -->
    <section class="stat-grid">
      <StatCard
        v-for="card in statCards"
        :key="card.label"
        :label="card.label"
        :value="card.value"
        :unit="card.unit"
        :icon="card.icon"
        :color="card.color"
        :hint="card.hint"
        :clickable="Boolean(card.components || card.paths)"
        @click="openCard(card)"
      />
    </section>

    <!-- 图表区 -->
    <section class="chart-grid">
      <div class="panel panel-wide">
        <div class="panel-head">
          <div class="panel-title">
            <span>出入库趋势</span>
            <span class="panel-sub">按天统计的入库量与出库量</span>
          </div>
          <el-radio-group v-model="trendDays" size="small" :disabled="trendLoading" @change="loadTrend">
            <el-radio-button :value="7">近 7 天</el-radio-button>
            <el-radio-button :value="30">近 30 天</el-radio-button>
          </el-radio-group>
        </div>
        <div v-loading="trendLoading" class="panel-body">
          <BaseChart v-if="trend.length" :option="trendOption" :height="300" />
          <EmptyState v-else compact title="暂无出入库流水" description="完成入库或出库审核后，这里会出现趋势曲线" />
        </div>
      </div>

      <div class="panel">
        <div class="panel-head">
          <div class="panel-title">
            <span>库存结构</span>
            <span class="panel-sub">按商品分类的库存量占比</span>
          </div>
        </div>
        <div v-loading="categoryLoading" class="panel-body">
          <BaseChart v-if="categoryChartData.length" :option="categoryOption" :height="286" />
          <EmptyState v-else compact title="暂无分类库存" description="商品与库存初始化后自动生成结构图" />
        </div>
      </div>

      <div class="panel">
        <div class="panel-head">
          <div class="panel-title">
            <span>各仓库存量</span>
            <span class="panel-sub">按仓库汇总的可用库存</span>
          </div>
        </div>
        <div v-loading="warehouseLoading" class="panel-body">
          <BaseChart v-if="warehouseChartData.length" :option="warehouseOption" :height="286" />
          <EmptyState v-else compact title="暂无仓库库存" description="仓库与库位建立后自动汇总" />
        </div>
      </div>
    </section>

    <!-- 待办 + 最近流水 -->
    <section class="bottom-grid">
      <div class="panel">
        <div class="panel-head">
          <div class="panel-title">
            <span>待办单据</span>
            <span class="panel-sub">共 {{ todoTotal }} 项待处理</span>
          </div>
          <el-button link type="primary" @click="loadTodo">刷新</el-button>
        </div>
        <div v-loading="todoLoading" class="panel-body">
          <div class="todo-list">
            <div
              v-for="row in todoRows"
              :key="row.key"
              class="todo-item"
              :class="{ 'is-zero': !row.value, 'is-link': Boolean(pickTarget(row.components, row.paths)) }"
              @click="goTo(row.components, row.paths, row.label)"
            >
              <div class="todo-icon" :style="{ background: `${row.color}1f`, color: row.color }">
                <el-icon :size="16"><component :is="row.icon" /></el-icon>
              </div>
              <div class="todo-info">
                <span class="todo-label">{{ row.label }}</span>
                <span class="todo-desc">{{ row.desc }}</span>
              </div>
              <span class="todo-value" :style="{ color: row.value ? row.color : '#cbd5e1' }">{{ row.value }}</span>
            </div>
          </div>
        </div>
      </div>

      <div class="panel">
        <div class="panel-head">
          <div class="panel-title">
            <span>最近库存流水</span>
            <span class="panel-sub">最新 {{ flows.length }} 条库存变动记录</span>
          </div>
          <el-button link type="primary" @click="goTo(['wms/stock/flow', 'wms/stock/index'], ['/stock/flow', '/wms/stock/flow'], '库存流水')">
            查看全部
          </el-button>
        </div>
        <div v-loading="flowLoading" class="panel-body panel-body-table">
          <el-table v-if="flows.length" :data="flows" size="small" :show-overflow-tooltip="true">
            <el-table-column label="时间" width="132">
              <template #default="{ row }">{{ row.time }}</template>
            </el-table-column>
            <el-table-column prop="goodsName" label="商品" min-width="140">
              <template #default="{ row }">{{ row.goodsName }}</template>
            </el-table-column>
            <el-table-column prop="locationCode" label="库位" width="88">
              <template #default="{ row }">{{ row.locationCode || '—' }}</template>
            </el-table-column>
            <el-table-column label="类型" width="76">
              <template #default="{ row }">
                <el-tag :type="row.tagType" size="small" effect="plain">{{ row.bizTypeText }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="变动" width="82" align="right">
              <template #default="{ row }">
                <span :style="{ color: row.qtyColor, fontWeight: 600 }">{{ row.qtyText }}</span>
              </template>
            </el-table-column>
          </el-table>
          <EmptyState v-else compact title="暂无库存流水" description="入库 / 出库 / 移库 / 盘点审核后写入" />
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import BaseChart from '@/components/BaseChart.vue'
import EmptyState from '@/components/EmptyState.vue'
import PageHeader from '@/components/PageHeader.vue'
import StatCard from '@/components/StatCard.vue'
import {
  getCategoryStock,
  getOverview,
  getRecentFlow,
  getTodo,
  getTrend,
  getWarehouseStock
} from '@/api/dashboard'
import { useUserStore } from '@/stores/user'

defineOptions({ name: 'Dashboard' })

const router = useRouter()
const userStore = useUserStore()

const loading = ref(false)
const overviewLoading = ref(false)
const trendLoading = ref(false)
const categoryLoading = ref(false)
const warehouseLoading = ref(false)
const todoLoading = ref(false)
const flowLoading = ref(false)

const overview = ref({})
const trend = ref([])
const category = ref([])
const warehouse = ref([])
const todo = ref({})
const flowList = ref([])
const trendDays = ref(7)

const BIZ_TYPE_MAP = {
  in: { text: '入库', type: 'success' },
  out: { text: '出库', type: 'warning' },
  transfer: { text: '移库', type: 'primary' },
  adjust: { text: '调整', type: 'info' },
  check: { text: '盘点', type: 'danger' },
  freeze: { text: '冻结', type: 'info' },
  unfreeze: { text: '解冻', type: 'success' }
}

/* ------------------------------ 路由可用性 ------------------------------ */
function resolvePath(candidates) {
  if (!candidates || !candidates.length) return ''
  const routes = router.getRoutes()
  for (const candidate of candidates) {
    const hit = routes.find((record) => record.path === candidate)
    if (hit) return hit.path
  }
  return ''
}

/** 优先取后端菜单里 component 对应的真实路径，其次按候选路径兜底 */
function pickTarget(components, paths) {
  const byMenu = userStore.findMenuPath(components)
  if (byMenu && router.getRoutes().some((record) => record.path === byMenu)) return byMenu
  return resolvePath(paths)
}

function goTo(components, paths, label) {
  const target = pickTarget(components, paths)
  if (!target) {
    if (label) ElMessage.info(`「${label}」模块暂未开放`)
    return
  }
  router.push(target)
}

function openCard(card) {
  if (!card.components && !card.paths) return
  goTo(card.components, card.paths, card.label)
}

/* ------------------------------ 指标卡 ------------------------------ */
const statCards = computed(() => {
  const data = overview.value || {}
  const pendingTotal =
    Number(todo.value?.pendingInbound || 0) +
    Number(todo.value?.pendingOutbound || 0) +
    Number(todo.value?.adjustPending || 0) +
    Number(todo.value?.transferPending || 0) +
    Number(todo.value?.checkRunning || 0) +
    Number(todo.value?.freezeActive || 0)
  return [
    {
      label: '商品数',
      value: data.goodsCount,
      unit: '种',
      icon: 'Goods',
      color: '#2563eb',
      hint: `${data.warehouseCount ?? '—'} 个仓库 · ${data.locationCount ?? '—'} 个库位`
    },
    {
      label: '库存总量',
      value: data.stockQty,
      unit: '件',
      icon: 'Box',
      color: '#0ea5e9',
      hint: `冻结 ${Number(data.frozenQty || 0).toLocaleString('zh-CN')} 件`
    },
    {
      label: '库存金额',
      value: data.stockAmount,
      unit: '元',
      icon: 'Money',
      color: '#10b981',
      hint: '按当前库存成本价核算'
    },
    {
      label: '低库存商品',
      value: data.lowStockCount,
      unit: '种',
      icon: 'Warning',
      color: '#f59e0b',
      hint: '低于安全库存下限',
      components: ['wms/alert/index'],
      paths: ['/alert/list', '/wms/alert/index']
    },
    {
      label: '临期商品',
      value: data.expiringCount,
      unit: '批',
      icon: 'Clock',
      color: '#ef4444',
      hint: '30 天内到期批次',
      components: ['wms/alert/index'],
      paths: ['/alert/list', '/wms/alert/index']
    },
    {
      label: '待办单据',
      value: pendingTotal,
      unit: '项',
      icon: 'Tickets',
      color: '#8b5cf6',
      hint: '待审核 / 盘点中 / 冻结中'
    }
  ]
})

/* ------------------------------ 趋势图 ------------------------------ */
const trendOption = computed(() => {
  const rows = trend.value || []
  const dates = rows.map((row) => String(row.date || '').slice(5))
  const inbound = rows.map((row) => Number(row.inboundQty || 0))
  const outbound = rows.map((row) => Number(row.outboundQty || 0))
  return {
    color: ['#2563eb', '#f59e0b'],
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    legend: {
      data: ['入库量', '出库量'],
      right: 4,
      top: 0,
      icon: 'roundRect',
      itemWidth: 10,
      itemHeight: 10,
      textStyle: { color: '#64748b', fontSize: 12 }
    },
    grid: { left: 4, right: 12, top: 38, bottom: 4, containLabel: true },
    xAxis: {
      type: 'category',
      data: dates,
      axisTick: { show: false },
      axisLine: { lineStyle: { color: '#e2e8f0' } },
      axisLabel: { color: '#94a3b8', fontSize: 11 }
    },
    yAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: '#f1f5f9' } },
      axisLabel: { color: '#94a3b8', fontSize: 11 }
    },
    series: [
      {
        name: '入库量',
        type: 'bar',
        barMaxWidth: 14,
        itemStyle: { borderRadius: [4, 4, 0, 0], color: '#2563eb' },
        data: inbound
      },
      {
        name: '出库量',
        type: 'bar',
        barMaxWidth: 14,
        itemStyle: { borderRadius: [4, 4, 0, 0], color: '#f59e0b' },
        data: outbound
      }
    ]
  }
})

/* ------------------------------ 库存结构饼图 ------------------------------ */
const categoryChartData = computed(() => {
  const list = (category.value || [])
    .map((item) => ({ name: item.categoryName || '未分类', value: Number(item.qty || 0) }))
    .filter((item) => item.value > 0)
    .sort((a, b) => b.value - a.value)
  if (list.length <= 8) return list
  const top = list.slice(0, 7)
  const rest = list.slice(7).reduce((sum, item) => sum + item.value, 0)
  return rest > 0 ? [...top, { name: '其他分类', value: rest }] : top
})

const categoryOption = computed(() => ({
  color: ['#2563eb', '#0ea5e9', '#10b981', '#f59e0b', '#8b5cf6', '#ef4444', '#14b8a6', '#94a3b8'],
  tooltip: { trigger: 'item', formatter: '{b}<br/>数量：{c}（{d}%）' },
  legend: {
    type: 'scroll',
    bottom: 0,
    icon: 'circle',
    itemWidth: 8,
    itemHeight: 8,
    textStyle: { color: '#64748b', fontSize: 11 }
  },
  series: [
    {
      name: '库存结构',
      type: 'pie',
      radius: ['44%', '68%'],
      center: ['50%', '44%'],
      avoidLabelOverlap: true,
      itemStyle: { borderColor: '#fff', borderWidth: 2 },
      label: { show: false },
      labelLine: { show: false },
      emphasis: {
        label: { show: true, fontSize: 13, fontWeight: 600, formatter: '{b}\n{d}%' }
      },
      data: categoryChartData.value
    }
  ]
}))

/* ------------------------------ 各仓库存柱状图 ------------------------------ */
const warehouseChartData = computed(() =>
  (warehouse.value || [])
    .map((item) => ({ name: item.warehouseName || '未命名仓库', value: Number(item.qty || 0) }))
    .filter((item) => item.value >= 0)
)

const warehouseOption = computed(() => {
  const rows = warehouseChartData.value
  return {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: 4, right: 24, top: 16, bottom: 4, containLabel: true },
    xAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: '#f1f5f9' } },
      axisLabel: { color: '#94a3b8', fontSize: 11 }
    },
    yAxis: {
      type: 'category',
      data: rows.map((row) => row.name),
      axisTick: { show: false },
      axisLine: { lineStyle: { color: '#e2e8f0' } },
      axisLabel: { color: '#475569', fontSize: 12 }
    },
    series: [
      {
        name: '库存量',
        type: 'bar',
        barMaxWidth: 16,
        itemStyle: {
          borderRadius: [0, 4, 4, 0],
          color: {
            type: 'linear',
            x: 0,
            y: 0,
            x2: 1,
            y2: 0,
            colorStops: [
              { offset: 0, color: '#38bdf8' },
              { offset: 1, color: '#2563eb' }
            ]
          }
        },
        label: { show: true, position: 'right', color: '#64748b', fontSize: 11 },
        data: rows.map((row) => row.value)
      }
    ]
  }
})

/* ------------------------------ 待办 ------------------------------ */
const TODO_META = [
  {
    key: 'pendingInbound',
    label: '待审核入库单',
    desc: '草稿提交后等待审核',
    icon: 'Download',
    color: '#2563eb',
    components: ['wms/inbound/index'],
    paths: ['/order/inbound', '/wms/inbound/index']
  },
  {
    key: 'pendingOutbound',
    label: '待审核出库单',
    desc: '审核后才会扣减库存',
    icon: 'Upload',
    color: '#f59e0b',
    components: ['wms/outbound/index'],
    paths: ['/order/outbound', '/wms/outbound/index']
  },
  {
    key: 'adjustPending',
    label: '待审核调整单',
    desc: '盘盈盘亏调整待确认',
    icon: 'SetUp',
    color: '#8b5cf6',
    components: ['wms/adjust/index'],
    paths: ['/stock/adjust', '/wms/adjust/index']
  },
  {
    key: 'transferPending',
    label: '待审核移库单',
    desc: '库位间转移待确认',
    icon: 'Sort',
    color: '#0ea5e9',
    components: ['wms/transfer/index'],
    paths: ['/stock/transfer', '/wms/transfer/index']
  },
  {
    key: 'checkRunning',
    label: '盘点进行中',
    desc: '已生成盘点单待录入实盘',
    icon: 'DocumentChecked',
    color: '#10b981',
    components: ['wms/check/index'],
    paths: ['/stock/check', '/wms/check/index']
  },
  {
    key: 'freezeActive',
    label: '冻结生效中',
    desc: '冻结库存不可出库',
    icon: 'Lock',
    color: '#ef4444',
    components: ['wms/freeze/index'],
    paths: ['/stock/freeze', '/wms/freeze/index']
  }
]

const todoRows = computed(() =>
  TODO_META.map((item) => ({ ...item, value: Number(todo.value?.[item.key] || 0) }))
)

const todoTotal = computed(() => todoRows.value.reduce((sum, row) => sum + row.value, 0))

/* ------------------------------ 最近流水 ------------------------------ */
const flows = computed(() =>
  (flowList.value || []).map((row) => {
    const type = BIZ_TYPE_MAP[row.bizType] || { text: row.bizType || '其他', type: 'info' }
    const change = Number(row.changeQty ?? row.quantity ?? 0)
    return {
      ...row,
      time: formatTime(row.createTime || row.flowTime || row.updateTime),
      goodsName: row.goodsName || row.goodsCode || '—',
      bizTypeText: type.text,
      tagType: type.type,
      qtyText: change > 0 ? `+${change}` : `${change}`,
      qtyColor: change > 0 ? '#059669' : change < 0 ? '#dc2626' : '#94a3b8'
    }
  })
)

function formatTime(value) {
  if (!value) return '—'
  return String(value).replace('T', ' ').slice(0, 19)
}

/* ------------------------------ 数据加载 ------------------------------ */
function unwrapList(data) {
  if (Array.isArray(data)) return data
  if (data && Array.isArray(data.list)) return data.list
  if (data && Array.isArray(data.records)) return data.records
  return []
}

async function loadOverview() {
  overviewLoading.value = true
  try {
    overview.value = (await getOverview()) || {}
  } catch (e) {
    overview.value = {}
  } finally {
    overviewLoading.value = false
  }
}

async function loadTrend() {
  trendLoading.value = true
  try {
    trend.value = unwrapList(await getTrend(trendDays.value))
  } catch (e) {
    trend.value = []
  } finally {
    trendLoading.value = false
  }
}

async function loadCategory() {
  categoryLoading.value = true
  try {
    category.value = unwrapList(await getCategoryStock())
  } catch (e) {
    category.value = []
  } finally {
    categoryLoading.value = false
  }
}

async function loadWarehouse() {
  warehouseLoading.value = true
  try {
    warehouse.value = unwrapList(await getWarehouseStock())
  } catch (e) {
    warehouse.value = []
  } finally {
    warehouseLoading.value = false
  }
}

async function loadTodo() {
  todoLoading.value = true
  try {
    todo.value = (await getTodo()) || {}
  } catch (e) {
    todo.value = {}
  } finally {
    todoLoading.value = false
  }
}

async function loadFlows() {
  flowLoading.value = true
  try {
    flowList.value = unwrapList(await getRecentFlow(10))
  } catch (e) {
    flowList.value = []
  } finally {
    flowLoading.value = false
  }
}

async function loadAll() {
  loading.value = true
  try {
    await Promise.allSettled([
      loadOverview(),
      loadTrend(),
      loadCategory(),
      loadWarehouse(),
      loadTodo(),
      loadFlows()
    ])
  } finally {
    loading.value = false
  }
}

onMounted(loadAll)
</script>

<style scoped>
.dashboard {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.stat-grid {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 12px;
}
.chart-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}
.panel-wide {
  grid-column: 1 / -1;
}
.bottom-grid {
  display: grid;
  grid-template-columns: 360px minmax(0, 1fr);
  gap: 12px;
}
.panel {
  position: relative;
  display: flex;
  flex-direction: column;
  background: #fff;
  border-radius: 10px;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
  min-width: 0;
  overflow: hidden;
}
.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 14px 16px 10px;
  flex-shrink: 0;
}
.panel-title {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}
.panel-title > span:first-child {
  font-size: 14px;
  font-weight: 600;
  color: #1e293b;
}
.panel-sub {
  font-size: 11.5px;
  color: #94a3b8;
}
.panel-body {
  flex: 1;
  min-height: 0;
  padding: 0 12px 12px;
}
.panel-body-table {
  padding: 0 0 8px;
  overflow-x: auto;
}

.todo-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding-top: 2px;
}
.todo-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 9px 8px;
  border-radius: 8px;
  transition: background 0.15s ease;
}
.todo-item.is-link {
  cursor: pointer;
}
.todo-item.is-link:hover {
  background: #f8fafc;
}
.todo-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  border-radius: 8px;
  flex-shrink: 0;
}
.todo-info {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  flex: 1;
}
.todo-label {
  font-size: 13px;
  color: #1e293b;
  font-weight: 500;
}
.todo-desc {
  font-size: 11px;
  color: #94a3b8;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.todo-value {
  font-size: 17px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

@media (max-width: 1440px) {
  .stat-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}
@media (max-width: 1180px) {
  .chart-grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .bottom-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
@media (max-width: 720px) {
  .stat-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
