<template>
  <div class="page-container alert-page">
    <!-- ---------------------------------------------------------- 预警总览 -->
    <section class="overview">
      <div class="overview-head">
        <div class="overview-title">
          预警总览
          <span class="overview-sub">实时按库存表统计 · 点击卡片可直接切换下方清单</span>
        </div>
        <div class="overview-chips">
          <span class="chip">
            <i class="chip-dot chip-dot--amber" />
            冻结中
            <b class="num">{{ cardsLoading ? '—' : fmtQty(summary.frozen) }}</b>
          </span>
          <span class="chip">
            <i class="chip-dot chip-dot--blue" />
            待盘点
            <b class="num">{{ cardsLoading ? '—' : fmtQty(summary.checkPending) }}</b>
          </span>
        </div>
      </div>

      <div class="metric-grid">
        <button
          v-for="tab in TABS"
          :key="tab.key"
          type="button"
          class="metric-card"
          :class="{ 'is-active': activeKey === tab.key }"
          :style="{ '--accent': tab.accent }"
          :aria-pressed="activeKey === tab.key"
          :title="`查看${tab.label}清单`"
          @click="selectTab(tab.key)"
        >
          <span class="metric-top">
            <span class="metric-icon">
              <el-icon :size="17"><component :is="tab.icon" /></el-icon>
            </span>
            <span class="metric-flag">查看中</span>
          </span>
          <span class="metric-label">{{ tab.label }}</span>
          <span class="metric-value num">
            {{ cardsLoading ? '—' : fmtQty(summary[tab.key]) }}<em>条</em>
          </span>
          <span class="metric-hint">{{ tab.desc }}</span>
          <span class="metric-accent" aria-hidden="true" />
        </button>
      </div>
    </section>

    <!-- ---------------------------------------------------------- 预警清单 -->
    <section class="wms-card panel">
      <!-- 横向 Tab + 工具条（滚动时吸顶） -->
      <div class="panel-toolbar">
        <div ref="tabbarRef" class="tabbar" role="tablist" aria-label="库存预警分类">
          <span class="tabbar-thumb" :style="thumbStyle" aria-hidden="true" />
          <button
            v-for="(tab, index) in TABS"
            :key="tab.key"
            :ref="(el) => setTabRef(el, index)"
            type="button"
            role="tab"
            class="tab-item"
            :class="{ 'is-active': activeKey === tab.key }"
            :style="{ '--accent': tab.accent }"
            :id="`alert-tab-${tab.key}`"
            :aria-selected="activeKey === tab.key"
            :aria-controls="`alert-panel-${tab.key}`"
            :tabindex="activeKey === tab.key ? 0 : -1"
            @click="selectTab(tab.key)"
            @keydown="onTabKeydown($event, index)"
          >
            <el-icon :size="15"><component :is="tab.icon" /></el-icon>
            <span class="tab-text">{{ tab.label }}</span>
            <span class="tab-count num" :class="{ 'is-zero': !num(summary[tab.key]) }">
              {{ num(summary[tab.key]) }}
            </span>
          </button>
        </div>

        <div class="toolbar-tools">
          <el-input
            v-model="keyword"
            class="search-input"
            :prefix-icon="Search"
            :placeholder="searchPlaceholder"
            clearable
          />
          <el-select
            v-if="activeKey === 'expiring'"
            v-model="filter.days"
            class="days-select"
            placeholder="临期天数"
            @change="reloadExpiring(true)"
          >
            <el-option v-for="opt in EXPIRING_OPTIONS" :key="opt.value" :label="opt.label" :value="opt.value" />
          </el-select>
          <el-select
            v-else
            v-model="filter.warehouseId"
            class="wh-select"
            placeholder="全部仓库"
            clearable
            filterable
            @change="reloadWarehouseScope"
          >
            <el-option
              v-for="w in warehouses"
              :key="w.id"
              :label="`${w.warehouseCode} ${w.warehouseName}`"
              :value="w.id"
            />
          </el-select>
          <el-tooltip content="导出当前清单 CSV" placement="top" :show-after="300">
            <el-button :icon="Download" :disabled="!activeRows.length" aria-label="导出当前清单" @click="exportCsv" />
          </el-tooltip>
          <el-button type="primary" :icon="Refresh" :loading="refreshing" @click="refreshAll">
            刷新
          </el-button>
        </div>
      </div>

      <!-- 当前口径 + 计数 + 更新时间 -->
      <div class="panel-meta">
        <span class="meta-hint">{{ activeTab.desc }}</span>
        <span class="meta-right">
          <span v-if="keyword" class="meta-filter">
            筛选「{{ keyword }}」<b class="num">{{ activeRows.length }}</b> / {{ rawRows.length }} 条
          </span>
          <span v-else>
            共 <b class="num">{{ rawRows.length }}</b> 条
          </span>
          <span v-if="updated[activeKey]" class="meta-time">更新于 {{ updated[activeKey] }}</span>
        </span>
      </div>

      <div class="panel-body">
        <Transition name="panel-swap" mode="out-in">
          <div
            :key="activeKey"
            class="tab-pane"
            role="tabpanel"
            :id="`alert-panel-${activeKey}`"
            :aria-labelledby="`alert-tab-${activeKey}`"
          >
            <!-- 低库存 -->
            <el-table
              v-if="activeKey === 'lowStock'"
              v-loading="loading.lowStock"
              element-loading-text="加载低库存预警…"
              :data="activeRows"
              border
              stripe
              row-key="goodsId"
              class="w-full"
              max-height="540"
            >
              <el-table-column prop="goodsCode" label="商品编码" width="116">
                <template #default="{ row }">
                  <button
                    type="button"
                    class="code-btn mono"
                    title="点击复制商品编码"
                    @click="copyText(row.goodsCode)"
                  >
                    {{ dash(row.goodsCode) }}
                  </button>
                </template>
              </el-table-column>
              <el-table-column prop="goodsName" label="商品名称" min-width="168" show-overflow-tooltip>
                <template #default="{ row }">{{ dash(row.goodsName) }}</template>
              </el-table-column>
              <el-table-column prop="unit" label="单位" width="58" align="center">
                <template #default="{ row }">{{ dash(row.unit) }}</template>
              </el-table-column>
              <el-table-column label="可用量" width="88" align="right">
                <template #default="{ row }">
                  <span class="num text-red-600 font-medium">{{ fmtQty(row.availableQty) }}</span>
                </template>
              </el-table-column>
              <el-table-column label="安全下限" width="88" align="right">
                <template #default="{ row }">
                  <span class="num text-gray-500">{{ fmtQty(row.safetyStockMin) }}</span>
                </template>
              </el-table-column>
              <el-table-column label="库存水位" width="122">
                <template #default="{ row }">
                  <div
                    class="level"
                    :title="`可用 ${fmtQty(row.availableQty)} / 下限 ${fmtQty(row.safetyStockMin)}`"
                  >
                    <span class="level-bar">
                      <i :style="{ width: `${barWidth(row._ratio)}%`, background: severityColor(row._ratio) }" />
                    </span>
                    <span class="level-text num" :style="{ color: severityColor(row._ratio) }">
                      {{ pct(row._ratio) }}%
                    </span>
                  </div>
                </template>
              </el-table-column>
              <el-table-column label="缺口" width="80" align="right">
                <template #default="{ row }">
                  <span class="num text-red-600 font-medium">{{ fmtQty(row.gap) }}</span>
                </template>
              </el-table-column>
              <el-table-column label="建议补货" width="92" align="right">
                <template #default="{ row }">
                  <el-tag type="warning" effect="plain" size="small" class="num">
                    {{ fmtQty(row.suggestionQty) }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column prop="supplierName" label="建议供应商" min-width="128" show-overflow-tooltip>
                <template #default="{ row }">{{ dash(row.supplierName) }}</template>
              </el-table-column>
              <template #empty>
                <EmptyState
                  icon="SuccessFilled"
                  title="没有低库存商品"
                  description="当前筛选范围内所有商品的可用量都不低于安全下限，暂时不需要补货。"
                  compact
                />
              </template>
            </el-table>

            <!-- 超储 -->
            <el-table
              v-else-if="activeKey === 'overStock'"
              v-loading="loading.overStock"
              element-loading-text="加载超储预警…"
              :data="activeRows"
              border
              stripe
              row-key="goodsId"
              class="w-full"
              max-height="540"
            >
              <el-table-column prop="goodsCode" label="商品编码" width="116">
                <template #default="{ row }">
                  <button
                    type="button"
                    class="code-btn mono"
                    title="点击复制商品编码"
                    @click="copyText(row.goodsCode)"
                  >
                    {{ dash(row.goodsCode) }}
                  </button>
                </template>
              </el-table-column>
              <el-table-column prop="goodsName" label="商品名称" min-width="176" show-overflow-tooltip>
                <template #default="{ row }">{{ dash(row.goodsName) }}</template>
              </el-table-column>
              <el-table-column prop="unit" label="单位" width="58" align="center">
                <template #default="{ row }">{{ dash(row.unit) }}</template>
              </el-table-column>
              <el-table-column label="总库存" width="96" align="right">
                <template #default="{ row }">
                  <span class="num text-red-600 font-medium">{{ fmtQty(row.totalQty) }}</span>
                </template>
              </el-table-column>
              <el-table-column label="安全上限" width="96" align="right">
                <template #default="{ row }">
                  <span class="num text-gray-500">{{ fmtQty(row.safetyStockMax) }}</span>
                </template>
              </el-table-column>
              <el-table-column label="超出比例" width="122">
                <template #default="{ row }">
                  <div class="level" :title="`超出 ${fmtQty(row.excess)} / 上限 ${fmtQty(row.safetyStockMax)}`">
                    <span class="level-bar">
                      <i :style="{ width: `${barWidth(row._ratio)}%`, background: '#ef4444' }" />
                    </span>
                    <span class="level-text num" style="color: #ef4444">{{ pct(row._ratio) }}%</span>
                  </div>
                </template>
              </el-table-column>
              <el-table-column label="超出量" width="92" align="right">
                <template #default="{ row }">
                  <el-tag type="danger" effect="plain" size="small" class="num">{{ fmtQty(row.excess) }}</el-tag>
                </template>
              </el-table-column>
              <el-table-column label="可用量" width="92" align="right">
                <template #default="{ row }">
                  <span class="num">{{ fmtQty(row.availableQty) }}</span>
                </template>
              </el-table-column>
              <template #empty>
                <EmptyState
                  icon="SuccessFilled"
                  title="没有超储商品"
                  description="当前筛选范围内没有超过安全上限的商品，库存结构健康。"
                  compact
                />
              </template>
            </el-table>

            <!-- 临期 -->
            <el-table
              v-else
              v-loading="loading.expiring"
              element-loading-text="加载临期库存…"
              :data="activeRows"
              border
              stripe
              class="w-full"
              max-height="540"
            >
              <el-table-column prop="goodsName" label="商品名称" min-width="176" show-overflow-tooltip>
                <template #default="{ row }">{{ dash(row.goodsName) }}</template>
              </el-table-column>
              <el-table-column prop="batchNo" label="批次号" width="140">
                <template #default="{ row }">
                  <span class="mono">{{ dash(row.batchNo) }}</span>
                </template>
              </el-table-column>
              <el-table-column prop="locationCode" label="库位" width="110">
                <template #default="{ row }">
                  <span class="mono">{{ dash(row.locationCode) }}</span>
                </template>
              </el-table-column>
              <el-table-column label="数量" width="90" align="right">
                <template #default="{ row }">
                  <span class="num">{{ fmtQty(row.quantity) }}</span>
                </template>
              </el-table-column>
              <el-table-column prop="expiryDate" label="到期日" width="118" align="center">
                <template #default="{ row }">
                  <span class="mono">{{ dash(row.expiryDate) }}</span>
                </template>
              </el-table-column>
              <el-table-column label="紧急度" width="118" align="center">
                <template #default="{ row }">
                  <el-tag :type="daysTag(row.daysLeft)" effect="light" size="small" class="num">
                    {{ daysText(row.daysLeft) }}
                  </el-tag>
                </template>
              </el-table-column>
              <template #empty>
                <EmptyState
                  icon="SuccessFilled"
                  title="没有临期库存"
                  description="所选临期天数内没有即将到期的库存批次，可以放心出库。"
                  compact
                />
              </template>
            </el-table>
          </div>
        </Transition>
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Warning, TrendCharts, Clock, Refresh, Download, Search } from '@element-plus/icons-vue'
import EmptyState from '@/components/EmptyState.vue'
import { alertApi, warehouseApi } from '@/api/wms'
import {
  EXPIRING_OPTIONS,
  cleanParams,
  dash,
  downloadText,
  fmtQty,
  num,
  pickDeepLink,
  queryAlertTab,
  toCsv,
  todayStamp
} from '@/views/wms/components/common'

defineOptions({ name: 'WmsAlert' })

/**
 * AI 浮窗 / 外部链接跳进来的 query（契约）：
 * /alert/list?tab=low|over|expiring
 * 越界的 tab（如 tab=xxx）直接忽略，回到默认的低库存。
 */
const DEEP_LINK_SPEC = {
  tab: queryAlertTab
}

const route = useRoute()

/* ------------------------------------------------------------------ 配置 */

const TABS = [
  {
    key: 'lowStock',
    label: '低库存',
    icon: Warning,
    accent: '#f59e0b',
    desc: '可用量低于安全库存下限，按缺口从大到小排列'
  },
  {
    key: 'overStock',
    label: '超储',
    icon: TrendCharts,
    accent: '#ef4444',
    desc: '总库存超过安全库存上限，按超出量从大到小排列'
  },
  {
    key: 'expiring',
    label: '临期',
    icon: Clock,
    accent: '#2563eb',
    desc: '按批次到期日统计，最紧急的批次排在前面'
  }
]

const TAB_INDEX = TABS.reduce((map, tab, index) => {
  map[tab.key] = index
  return map
}, {})

/* ------------------------------------------------------------------ 状态 */

const activeKey = ref('lowStock')
const keyword = ref('')
const filter = reactive({ warehouseId: null, days: 30 })

const warehouses = ref([])
const cardsLoading = ref(false)
const summary = reactive({ lowStock: 0, overStock: 0, expiring: 0, frozen: 0, checkPending: 0 })

/** 每个 Tab 独立的数据/加载/时间戳，切换时互不覆盖进度 */
const lists = reactive({ lowStock: [], overStock: [], expiring: [] })
const loading = reactive({ lowStock: false, overStock: false, expiring: false })
const loaded = reactive({ lowStock: false, overStock: false, expiring: false })
const updated = reactive({ lowStock: '', overStock: '', expiring: '' })

const activeTab = computed(() => TABS[TAB_INDEX[activeKey.value]] || TABS[0])
const searchPlaceholder = computed(() =>
  activeKey.value === 'expiring' ? '搜索批次 / 库位' : '搜索编码 / 名称'
)
const refreshing = computed(() => Object.values(loading).some(Boolean))

/* ------------------------------------------------------------- 横向下划线 */

const tabbarRef = ref(null)
const tabEls = ref([])
const thumb = reactive({ left: 0, width: 0, ready: false })

const thumbStyle = computed(() => ({
  transform: `translateX(${thumb.left}px)`,
  width: `${thumb.width}px`,
  opacity: thumb.ready ? 1 : 0
}))

function setTabRef(el, index) {
  if (el) tabEls.value[index] = el
}

function measureThumb() {
  const el = tabEls.value[TAB_INDEX[activeKey.value]]
  if (!el) return
  thumb.left = el.offsetLeft
  thumb.width = el.offsetWidth
  thumb.ready = true
}

/* ------------------------------------------------------------------ 数据 */

const loaders = {
  lowStock: () => alertApi.lowStock(cleanParams({ warehouseId: filter.warehouseId })),
  overStock: () => alertApi.overStock(cleanParams({ warehouseId: filter.warehouseId })),
  expiring: () => alertApi.expiring(cleanParams({ days: filter.days || 30 }))
}

function stamp() {
  return new Date().toLocaleTimeString('zh-CN', { hour12: false })
}

async function loadTab(key, force = false) {
  if (loading[key]) return
  if (loaded[key] && !force) return
  loading[key] = true
  try {
    const data = await loaders[key]()
    lists[key] = Array.isArray(data) ? data : []
    loaded[key] = true
    updated[key] = stamp()
  } catch {
    lists[key] = []
  } finally {
    loading[key] = false
  }
}

async function loadSummary() {
  cardsLoading.value = true
  try {
    const data = (await alertApi.summary()) || {}
    summary.lowStock = num(data.lowStock)
    summary.overStock = num(data.overStock)
    summary.expiring = num(data.expiring)
    summary.frozen = num(data.frozen)
    summary.checkPending = num(data.checkPending)
  } catch {
    // request 层已提示
  } finally {
    cardsLoading.value = false
  }
}

async function loadWarehouses() {
  try {
    warehouses.value = (await warehouseApi.list()) || []
  } catch {
    warehouses.value = []
  }
}

/** 仓库范围变化：两个按仓汇总的 Tab 需要重新拉取 */
function reloadWarehouseScope() {
  ;['lowStock', 'overStock'].forEach((key) => {
    loaded[key] = false
    lists[key] = []
  })
  if (activeKey.value !== 'expiring') loadTab(activeKey.value)
}

function reloadExpiring(force = false) {
  loadTab('expiring', force)
}

async function refreshAll() {
  await Promise.all([loadSummary(), loadTab(activeKey.value, true)])
  ElMessage.success('已刷新')
}

/* ------------------------------------------------------------------ 交互 */

function selectTab(key) {
  if (!key || key === activeKey.value) return
  activeKey.value = key
  keyword.value = ''
  measureThumb()
  loadTab(key)
}

function onTabKeydown(event, index) {
  const last = TABS.length - 1
  let next = -1
  if (event.key === 'ArrowRight') next = index === last ? 0 : index + 1
  else if (event.key === 'ArrowLeft') next = index === 0 ? last : index - 1
  else if (event.key === 'Home') next = 0
  else if (event.key === 'End') next = last
  else if (event.key === 'Enter' || event.key === ' ') {
    event.preventDefault()
    selectTab(TABS[index].key)
    return
  }
  if (next < 0) return
  event.preventDefault()
  selectTab(TABS[next].key)
  tabEls.value[next]?.focus()
}

function resizeWatcher() {
  measureThumb()
}

async function copyText(value) {
  if (!value) return
  try {
    await navigator.clipboard.writeText(String(value))
    ElMessage.success(`已复制 ${value}`)
  } catch {
    ElMessage.warning('当前浏览器不允许写剪贴板，请手动选择复制')
  }
}

/* --------------------------------------------------------------- 派生数据 */

const rawRows = computed(() => {
  const key = activeKey.value
  const rows = (lists[key] || []).map((row) => enrich(key, row))
  if (key === 'lowStock') return rows.sort((a, b) => num(b.gap) - num(a.gap))
  if (key === 'overStock') return rows.sort((a, b) => num(b.excess) - num(a.excess))
  return rows.sort((a, b) => num(a.daysLeft) - num(b.daysLeft))
})

const activeRows = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  if (!kw) return rawRows.value
  return rawRows.value.filter((row) =>
    [row.goodsCode, row.goodsName, row.batchNo, row.locationCode, row.supplierName]
      .filter(Boolean)
      .some((field) => String(field).toLowerCase().includes(kw))
  )
})

/** 给每行补一个水位比例（可能 >1，超储时真实反映超出幅度），用于条状可视化 */
function enrich(key, row) {
  if (key === 'lowStock') {
    const min = num(row.safetyStockMin)
    const ratio = min > 0 ? Math.min(num(row.availableQty) / min, 1) : 0
    return { ...row, _ratio: ratio }
  }
  if (key === 'overStock') {
    const max = num(row.safetyStockMax)
    const excess = num(row.excess)
    const ratio = max > 0 ? excess / max : 1
    return { ...row, _ratio: ratio }
  }
  return { ...row }
}

function pct(ratio) {
  return Math.round(num(ratio) * 100)
}

/** 进度条宽度最多铺满，数值文案保留真实比例（超储可能 >100%） */
function barWidth(ratio) {
  return Math.min(pct(ratio), 100)
}

function severityColor(ratio) {
  const value = num(ratio)
  if (value < 0.4) return '#dc2626'
  if (value < 0.75) return '#f97316'
  return '#f59e0b'
}

function daysTag(daysLeft) {
  const days = num(daysLeft)
  if (days < 0) return 'danger'
  if (days <= 7) return 'danger'
  if (days <= 15) return 'warning'
  return 'info'
}

function daysText(daysLeft) {
  const days = num(daysLeft)
  if (days < 0) return `已过期 ${Math.abs(days)} 天`
  if (days === 0) return '今天到期'
  return `剩 ${days} 天`
}

/* ------------------------------------------------------------------ 导出 */

const EXPORT_COLUMNS = {
  lowStock: [
    { label: '商品编码', key: 'goodsCode' },
    { label: '商品名称', key: 'goodsName' },
    { label: '单位', key: 'unit' },
    { label: '总库存', key: 'totalQty' },
    { label: '可用量', key: 'availableQty' },
    { label: '安全下限', key: 'safetyStockMin' },
    { label: '缺口', key: 'gap' },
    { label: '建议补货量', key: 'suggestionQty' },
    { label: '建议供应商', key: 'supplierName' }
  ],
  overStock: [
    { label: '商品编码', key: 'goodsCode' },
    { label: '商品名称', key: 'goodsName' },
    { label: '单位', key: 'unit' },
    { label: '总库存', key: 'totalQty' },
    { label: '安全上限', key: 'safetyStockMax' },
    { label: '超出量', key: 'excess' },
    { label: '可用量', key: 'availableQty' }
  ],
  expiring: [
    { label: '商品名称', key: 'goodsName' },
    { label: '批次号', key: 'batchNo' },
    { label: '库位', key: 'locationCode' },
    { label: '数量', key: 'quantity' },
    { label: '到期日', key: 'expiryDate' },
    { label: '剩余天数', key: 'daysLeft' }
  ]
}

function exportCsv() {
  const key = activeKey.value
  const rows = activeRows.value
  if (!rows.length) return
  const name = `库存预警-${activeTab.value.label}-${todayStamp()}.csv`
  downloadText(name, toCsv(EXPORT_COLUMNS[key], rows))
  ElMessage.success(`已导出 ${rows.length} 条记录`)
}

/* --------------------------------------------------------------- 生命周期 */

onMounted(async () => {
  // 深链：tab=low|over|expiring → 内部 key，先切 Tab 再加载，避免先拉错 Tab 的数据
  const deep = pickDeepLink(route.query, DEEP_LINK_SPEC)
  const hitKeys = Object.keys(deep)
  if (deep.tab && TAB_INDEX[deep.tab] !== undefined) activeKey.value = deep.tab

  await Promise.all([loadWarehouses(), loadSummary()])
  await loadTab(activeKey.value)
  measureThumb()
  window.addEventListener('resize', resizeWatcher)
  if (hitKeys.length) router.replace({ path: route.path, query: pruneQuery(route.query, Object.keys(DEEP_LINK_SPEC)) })
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', resizeWatcher)
})
</script>

<style scoped>
/* --------------------------------------------------------------- 设计变量 */
.alert-page {
  --ink: #0f172a;
  --ink-2: #475569;
  --ink-3: #94a3b8;
  --line: #e8edf3;
  --line-soft: #eef2f7;
  --surface: #f8fafc;
  --accent: #2563eb;
}

.num {
  font-variant-numeric: tabular-nums;
  font-feature-settings: 'tnum' 1;
}

.mono {
  font-family: Consolas, Monaco, 'Courier New', monospace;
}

/* ------------------------------------------------------------------ 总览 */
.overview {
  background: #fff;
  border-radius: 10px;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
  padding: 14px 16px 16px;
}

.overview-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}

.overview-title {
  display: flex;
  align-items: baseline;
  gap: 8px;
  font-size: 14px;
  font-weight: 600;
  color: var(--ink);
}

.overview-sub {
  font-size: 11.5px;
  font-weight: 400;
  color: var(--ink-3);
}

.overview-chips {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 24px;
  padding: 0 10px;
  border-radius: 999px;
  background: var(--surface);
  border: 1px solid var(--line);
  font-size: 11.5px;
  color: var(--ink-2);
}

.chip b {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink);
}

.chip-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
}
.chip-dot--amber {
  background: #f59e0b;
}
.chip-dot--blue {
  background: #2563eb;
}

/* 指标卡（同时是 Tab 切换入口） */
.metric-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.metric-card {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
  padding: 13px 15px 15px;
  text-align: left;
  background: #fff;
  border: 1px solid var(--line);
  border-radius: 10px;
  cursor: pointer;
  overflow: hidden;
  transition: border-color 0.18s ease, box-shadow 0.18s ease, transform 0.18s ease,
    background-color 0.18s ease;
}

.metric-card:hover {
  border-color: color-mix(in srgb, var(--accent) 35%, #e8edf3);
  box-shadow: 0 6px 18px rgba(15, 23, 42, 0.08);
  transform: translateY(-1px);
}

.metric-card:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.metric-card.is-active {
  border-color: color-mix(in srgb, var(--accent) 55%, #e8edf3);
  background: color-mix(in srgb, var(--accent) 4%, #fff);
  box-shadow: 0 4px 16px rgba(15, 23, 42, 0.07);
}

.metric-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  margin-bottom: 6px;
}

.metric-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  border-radius: 8px;
  background: color-mix(in srgb, var(--accent) 12%, #fff);
  color: var(--accent);
}

.metric-flag {
  font-size: 10.5px;
  color: var(--accent);
  background: color-mix(in srgb, var(--accent) 10%, #fff);
  border: 1px solid color-mix(in srgb, var(--accent) 26%, #fff);
  border-radius: 999px;
  padding: 1px 7px;
  opacity: 0;
  transform: translateY(-2px);
  transition: opacity 0.18s ease, transform 0.18s ease;
}

.metric-card.is-active .metric-flag {
  opacity: 1;
  transform: translateY(0);
}

.metric-label {
  font-size: 12.5px;
  color: var(--ink-2);
}

.metric-value {
  display: flex;
  align-items: baseline;
  gap: 4px;
  font-size: 24px;
  font-weight: 600;
  line-height: 1.25;
  color: var(--accent);
}

.metric-value em {
  font-size: 11.5px;
  font-style: normal;
  font-weight: 400;
  color: var(--ink-3);
}

.metric-hint {
  font-size: 11.5px;
  color: var(--ink-3);
  line-height: 1.5;
}

.metric-accent {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  height: 3px;
  background: var(--accent);
  opacity: 0;
  transform: scaleX(0.4);
  transform-origin: left center;
  transition: opacity 0.18s ease, transform 0.24s cubic-bezier(0.4, 0, 0.2, 1);
}

.metric-card.is-active .metric-accent {
  opacity: 1;
  transform: scaleX(1);
}

/* ------------------------------------------------------------- 清单卡片 */
.panel {
  margin-top: 14px;
  padding-bottom: 12px;
}

.panel-toolbar {
  position: sticky;
  top: 0;
  z-index: 5;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding: 10px 12px;
  background: rgba(255, 255, 255, 0.94);
  backdrop-filter: blur(6px);
  border-bottom: 1px solid var(--line-soft);
  border-radius: 10px 10px 0 0;
}

/* ---- 横向分段式 Tab ---- */
.tabbar {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 2px;
  padding: 4px;
  background: #f1f5f9;
  border: 1px solid var(--line);
  border-radius: 12px;
  max-width: 100%;
  flex: 0 0 auto;
  overflow-x: auto;
  scrollbar-width: none;
}
.tabbar::-webkit-scrollbar {
  display: none;
}

.tabbar-thumb {
  position: absolute;
  top: 4px;
  left: 0;
  height: calc(100% - 8px);
  border-radius: 9px;
  background: #fff;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.12), 0 0 0 1px rgba(15, 23, 42, 0.04);
  transition: transform 0.26s cubic-bezier(0.4, 0, 0.2, 1), width 0.26s cubic-bezier(0.4, 0, 0.2, 1),
    opacity 0.15s ease;
  pointer-events: none;
}

.tab-item {
  position: relative;
  z-index: 1;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 34px;
  padding: 0 14px;
  border: 0;
  border-radius: 9px;
  background: transparent;
  color: var(--ink-2);
  font-size: 13.5px;
  white-space: nowrap;
  cursor: pointer;
  transition: color 0.16s ease;
}

.tab-item:hover {
  color: var(--ink);
}

.tab-item:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 1px;
}

.tab-item.is-active {
  color: var(--accent);
  font-weight: 600;
}

.tab-item .el-icon {
  color: currentColor;
  opacity: 0.75;
}

.tab-item.is-active .el-icon {
  opacity: 1;
}

.tab-count {
  min-width: 20px;
  height: 18px;
  padding: 0 5px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 9px;
  border: 1px solid color-mix(in srgb, var(--accent) 24%, #fff);
  font-size: 11px;
  font-weight: 600;
  color: var(--accent);
  background: color-mix(in srgb, var(--accent) 11%, #fff);
  transition: background-color 0.16s ease, color 0.16s ease, border-color 0.16s ease;
}

.tab-count.is-zero {
  border-color: transparent;
  background: #eef2f7;
  color: #a8b6c8;
}

.tab-item:hover .tab-count {
  background: color-mix(in srgb, var(--accent) 18%, #fff);
}

.tab-item.is-active .tab-count {
  background: var(--accent);
  border-color: var(--accent);
  color: #fff;
}

/* ---- 工具条右侧 ---- */
.toolbar-tools {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.search-input {
  width: 208px;
}

.wh-select {
  width: 176px;
}

.days-select {
  width: 138px;
}

/* ---- 口径 / 计数 ---- */
.panel-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding: 9px 14px;
  border-bottom: 1px solid var(--line-soft);
  font-size: 11.5px;
  color: var(--ink-3);
}

.meta-hint {
  position: relative;
  padding-left: 10px;
  color: #64748b;
}

.meta-hint::before {
  content: '';
  position: absolute;
  left: 0;
  top: 50%;
  width: 3px;
  height: 11px;
  margin-top: -5.5px;
  border-radius: 2px;
  background: var(--accent);
  opacity: 0.55;
}

.meta-right {
  display: inline-flex;
  align-items: center;
  gap: 12px;
}

.meta-right b {
  color: var(--ink-2);
  font-weight: 600;
}

.meta-filter {
  color: #1d4ed8;
}

.meta-time {
  padding-left: 12px;
  border-left: 1px solid var(--line);
  color: #b3c0d1;
}

/* ---- 面板内容 ---- */
.panel-body {
  padding: 12px 14px 0;
}

.tab-pane {
  min-height: 180px;
}

/* Tab 切换过渡 */
.panel-swap-enter-active,
.panel-swap-leave-active {
  transition: opacity 0.16s ease, transform 0.16s ease;
}
.panel-swap-enter-from {
  opacity: 0;
  transform: translateY(6px);
}
.panel-swap-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}

/* ---- 表格微调 ---- */
.panel-body :deep(.el-table) {
  --el-table-border-color: var(--line-soft);
  --el-table-header-bg-color: #f8fafc;
  --el-table-header-text-color: #475569;
  --el-table-row-hover-bg-color: #f5f9ff;
  font-size: 13px;
}

.panel-body :deep(.el-table th.el-table__cell) {
  font-weight: 600;
  font-size: 12.5px;
  background: #f8fafc;
}

.panel-body :deep(.el-table .cell) {
  line-height: 1.5;
}

/* 编码可点击复制 */
.code-btn {
  padding: 0;
  border: 0;
  background: transparent;
  font-size: 12.5px;
  color: #475569;
  cursor: pointer;
  border-bottom: 1px dashed transparent;
  transition: color 0.15s ease, border-color 0.15s ease;
}

.code-btn:hover {
  color: var(--accent);
  border-bottom-color: color-mix(in srgb, var(--accent) 45%, transparent);
}

.code-btn:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
  border-radius: 3px;
}

/* 水位条 */
.level {
  display: flex;
  align-items: center;
  gap: 8px;
}

.level-bar {
  position: relative;
  flex: 1;
  height: 6px;
  border-radius: 3px;
  background: #eef2f7;
  overflow: hidden;
}

.level-bar i {
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  border-radius: 3px;
  transition: width 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.level-text {
  flex-shrink: 0;
  font-size: 11.5px;
  font-weight: 600;
  text-align: right;
  min-width: 34px;
}

/* ---- 响应式 ---- */
@media (max-width: 1440px) {
  .search-input {
    width: 186px;
  }
  .wh-select {
    width: 162px;
  }
}

@media (max-width: 1240px) {
  .search-input {
    width: 152px;
  }
  .wh-select {
    width: 148px;
  }
  .days-select {
    width: 130px;
  }
  .metric-hint {
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }
}

@media (max-width: 900px) {
  .metric-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .panel-toolbar {
    align-items: stretch;
  }
  .tabbar {
    width: 100%;
  }
  .toolbar-tools {
    width: 100%;
  }
  .search-input {
    flex: 1;
    min-width: 140px;
    width: auto;
  }
}

@media (max-width: 560px) {
  .metric-grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .overview-head {
    align-items: flex-start;
  }
  .overview-title {
    flex-direction: column;
    gap: 2px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .tabbar-thumb,
  .metric-card,
  .metric-accent,
  .panel-swap-enter-active,
  .panel-swap-leave-active,
  .level-bar i {
    transition: none;
  }
}
</style>
