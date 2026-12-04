/**
 * WMS 前端公共字典与工具（业务页共用，避免每个页面各写一份）
 * 说明：dicts 取值全部来自 docs/04-接口契约.md 与 wms.sql 的枚举定义。
 */
import { areaApi, categoryApi } from '@/api/wms'

/* --------------------------------------------------------------- 单据状态 */

const ORDER_STATUS_MAP = {
  0: { label: '草稿', type: 'info' },
  1: { label: '待审核', type: 'warning' },
  2: { label: '已完成', type: 'success' },
  3: { label: '已作废', type: 'danger' }
}

/** 单据状态文案，doneText 用于把「已完成」替换为「已入库 / 已出库」等 */
export function orderStatusLabel(status, doneText) {
  const hit = ORDER_STATUS_MAP[Number(status)]
  if (!hit) return '-'
  if (Number(status) === 2 && doneText) return doneText
  return hit.label
}

export function orderStatusType(status) {
  return ORDER_STATUS_MAP[Number(status)]?.type || 'info'
}

/** 主数据状态：1 启用 / 0 停用 */
export function enableLabel(status) {
  return Number(status) === 1 ? '启用' : '停用'
}

export function enableType(status) {
  return Number(status) === 1 ? 'success' : 'info'
}

/* ------------------------------------------------------------------ 枚举 */

export const AREA_TYPES = [
  { value: 'normal', label: '常温区', type: 'primary' },
  { value: 'cold', label: '冷藏区', type: 'info' },
  { value: 'hazard', label: '危化区', type: 'danger' },
  { value: 'return', label: '退货区', type: 'warning' }
]

export const LOCATION_TYPES = [
  { value: 'shelf', label: '货架', type: 'primary' },
  { value: 'pallet', label: '托盘', type: 'warning' },
  { value: 'floor', label: '地堆', type: 'info' }
]

export const INBOUND_TYPES = [
  { value: 'purchase', label: '采购入库', type: 'primary' },
  { value: 'return', label: '退货入库', type: 'warning' },
  { value: 'other', label: '其他', type: 'info' }
]

export const OUTBOUND_TYPES = [
  { value: 'sale', label: '销售出库', type: 'primary' },
  { value: 'transfer', label: '调拨出库', type: 'warning' },
  { value: 'other', label: '其他', type: 'info' }
]

export const ADJUST_TYPES = [
  { value: 'profit', label: '盘盈', type: 'success' },
  { value: 'loss', label: '盘亏', type: 'danger' }
]

export const CHECK_TYPES = [
  { value: 'full', label: '全盘', type: 'primary' },
  { value: 'partial', label: '抽盘', type: 'warning' }
]

export const FREEZE_STATUS = [
  { value: 1, label: '冻结中', type: 'warning' },
  { value: 2, label: '已解冻', type: 'success' }
]

export const BIZ_TYPES = [
  { value: 'in', label: '入库', type: 'success' },
  { value: 'out', label: '出库', type: 'danger' },
  { value: 'transfer', label: '移库', type: 'primary' },
  { value: 'adjust', label: '调整', type: 'warning' },
  { value: 'check', label: '盘点', type: 'info' },
  { value: 'freeze', label: '冻结', type: 'warning' },
  { value: 'unfreeze', label: '解冻', type: 'success' }
]

export const MENU_TYPES = [
  { value: 'M', label: '目录', type: 'warning' },
  { value: 'C', label: '菜单', type: 'primary' },
  { value: 'F', label: '按钮', type: 'info' }
]

export const EXPIRING_OPTIONS = [
  { value: 7, label: '7 天内临期' },
  { value: 15, label: '15 天内临期' },
  { value: 30, label: '30 天内临期' },
  { value: 60, label: '60 天内临期' }
]

/** 单据来源：手工建单 / AI 代建草稿（后端 wms_inbound_order.source / wms_outbound_order.source） */
export const ORDER_SOURCES = [
  { value: 'manual', label: '人工' },
  { value: 'ai', label: 'AI 草稿' }
]

/** 列表页「AI 草稿」入口与空态文案（入库/出库共用，保证两页话术一致） */
export const AI_DRAFT_TIP = '由 AI 助手生成，需人工审核后才会影响库存'

export function aiDraftEmptyText(docLabel) {
  return `暂无 AI 草稿。在右下角 AI 助手里说"帮我建一张 XX 的${docLabel}草稿"即可生成，生成后会出现在这里。`
}

/** 菜单管理常用图标（与 wms.sql 种子一致，可直接手输其它已注册图标名） */
export const COMMON_ICONS = [
  'Setting', 'User', 'UserFilled', 'Menu', 'Files', 'OfficeBuilding', 'Grid', 'Location',
  'CollectionTag', 'Goods', 'Van', 'Avatar', 'Document', 'Download', 'Upload', 'Box',
  'DataLine', 'Sort', 'Switch', 'EditPen', 'Tickets', 'Lock', 'Warning', 'Bell',
  'DataAnalysis', 'Odometer', 'ChatDotRound', 'MagicStick', 'House', 'List', 'Histogram'
]

/* -------------------------------------------------------------- 字典查询 */

export function dictLabel(list, value, fallback = '-') {
  const hit = (list || []).find((it) => String(it.value) === String(value))
  return hit ? hit.label : fallback
}

export function dictType(list, value, fallback = 'info') {
  const hit = (list || []).find((it) => String(it.value) === String(value))
  return hit ? hit.type : fallback
}

/* ---------------------------------------------------------------- 工具 */

/** 去掉空串 / null / undefined，避免后端把空字符串当过滤条件 */
export function cleanParams(obj) {
  const out = {}
  Object.keys(obj || {}).forEach((key) => {
    const val = obj[key]
    if (val !== '' && val !== null && val !== undefined) out[key] = val
  })
  return out
}

export function num(value) {
  const n = Number(value)
  return Number.isFinite(n) ? n : 0
}

/** 数量：千分位 + 最多两位小数，去尾零 */
export function fmtQty(value) {
  const n = Number(value)
  if (!Number.isFinite(n)) return '-'
  return n.toLocaleString('zh-CN', { maximumFractionDigits: 2 })
}

/** 金额：千分位 + 固定两位小数 */
export function fmtMoney(value) {
  const n = Number(value)
  if (!Number.isFinite(n)) return '-'
  return n.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

/** 空值占位 */
export function dash(value) {
  return value === null || value === undefined || value === '' ? '-' : value
}

/** YYYYMMDD */
export function todayStamp(date = new Date()) {
  const y = date.getFullYear()
  const m = String(date.getMonth() + 1).padStart(2, '0')
  const d = String(date.getDate()).padStart(2, '0')
  return `${y}${m}${d}`
}

function csvCell(value) {
  const text = value === null || value === undefined ? '' : String(value)
  return `"${text.replace(/"/g, '""')}"`
}

/**
 * 生成 CSV 文本（不含 BOM）
 * @param {Array<{label:string,key:string,fmt?:Function}>} columns
 * @param {Array<Object>} rows
 */
export function toCsv(columns, rows) {
  const head = columns.map((c) => csvCell(c.label)).join(',')
  const body = (rows || []).map((row) =>
    columns
      .map((c) => {
        const raw = typeof c.fmt === 'function' ? c.fmt(row) : row[c.key]
        return csvCell(raw)
      })
      .join(',')
  )
  return [head, ...body].join('\r\n')
}

/** 下载文本为文件（自动加 UTF-8 BOM，Excel 打开不乱码） */
export function downloadText(filename, content, mime = 'text/csv;charset=utf-8') {
  const blob = new Blob(['\uFEFF' + content], { type: mime })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  setTimeout(() => URL.revokeObjectURL(url), 1200)
}

/** 数组转树（按 parentId），父节点不存在的当作根节点，保证筛选后不丢数据 */
export function buildTree(list, { idKey = 'id', parentKey = 'parentId', childrenKey = 'children' } = {}) {
  const nodes = (list || []).map((it) => ({ ...it, [childrenKey]: [] }))
  const map = new Map()
  nodes.forEach((node) => map.set(node[idKey], node))
  const roots = []
  nodes.forEach((node) => {
    const parentId = node[parentKey]
    const parent = parentId === null || parentId === undefined ? null : map.get(parentId)
    if (parent && parent !== node) {
      parent[childrenKey].push(node)
    } else {
      roots.push(node)
    }
  })
  return roots
}

/** 拉取库区下拉（按仓库过滤）——基础资料与单据选择共用。area/list 支持 warehouseId 且无 pageSize 上限 */
export async function fetchAreaOptions(warehouseId) {
  if (!warehouseId) return []
  const data = await areaApi.list({ warehouseId })
  return data || []
}

/** 拉取商品分类树（用于 el-tree-select），统一成 {value,label,children} */
export async function fetchCategoryTree() {
  // 优先用 /category/tree（已按 parentId 建好树，不受 pageSize 上限影响）
  const tree = await categoryApi.tree()
  const walk = (nodes) =>
    (nodes || []).map((node) => ({
      value: node.id ?? node.value,
      label: node.label || node.categoryName,
      children: walk(node.children)
    }))
  const result = walk(tree)
  if (result.length) return result

  // 兜底：tree 接口异常时用分页数据自行建树
  const data = await categoryApi.page({ pageNum: 1, pageSize: 500, status: 1 })
  const nodes = (data?.list || []).map((it) => ({
    value: it.id,
    label: it.categoryName,
    parentId: it.parentId,
    children: []
  }))
  const map = new Map()
  nodes.forEach((node) => map.set(node.value, node))
  const roots = []
  nodes.forEach((node) => {
    const parent = map.get(node.parentId)
    if (parent) parent.children.push(node)
    else roots.push(node)
  })
  return roots
}

/* ------------------------------------------------------- AI 深链 query */

/**
 * 深链 query 的取值规则（供 pickDeepLink 使用）。
 * 约定：入参已 trim 且非空；返回 null / undefined 表示越界，直接丢弃。
 */

/** 文本：原样保留 */
export function queryText(value) {
  return String(value == null ? '' : value)
}

/** 正整数 id（warehouseId / goodsId / categoryId ...） */
export function queryId(value) {
  const text = String(value == null ? '' : value).trim()
  if (!/^\d+$/.test(text)) return null
  const id = Number(text)
  return Number.isSafeInteger(id) && id > 0 ? id : null
}

/** 单据状态：只接受 0 / 1 / 2 / 3（见契约 1.4） */
export function queryOrderStatus(value) {
  const text = String(value == null ? '' : value).trim()
  if (!/^\d+$/.test(text)) return null
  const status = Number(text)
  return [0, 1, 2, 3].includes(status) ? status : null
}

/** 单据来源：只接受 manual / ai */
export function queryOrderSource(value) {
  const text = String(value == null ? '' : value).trim().toLowerCase()
  return ORDER_SOURCES.some((item) => item.value === text) ? text : null
}

/**
 * 按白名单解析深链 query，越界值一律忽略。
 * @param {Object} query vue-router 的 route.query
 * @param {Object<string, Function|true>} spec 键 → 取值函数（true 表示按文本处理）
 * @returns {Object} 只包含命中且合法的键
 */
export function pickDeepLink(query, spec) {
  const rules = spec || {}
  const out = {}
  Object.keys(rules).forEach((key) => {
    const raw = query ? query[key] : undefined
    if (raw === undefined || raw === null) return
    // 同名参数重复出现时取最后一个
    const first = Array.isArray(raw) ? raw[raw.length - 1] : raw
    const text = String(first === undefined || first === null ? '' : first).trim()
    if (!text) return
    const rule = rules[key]
    const parsed = typeof rule === 'function' ? rule(text) : text
    if (parsed === null || parsed === undefined || parsed === '') return
    out[key] = parsed
  })
  return out
}

/** 清掉已消费的 query 键（保留其它无关参数），避免刷新/回退时重复触发深链 */
export function pruneQuery(query, keys) {
  const drop = new Set(keys || [])
  const out = {}
  Object.keys(query || {}).forEach((key) => {
    if (!drop.has(key)) out[key] = query[key]
  })
  return out
}

/** 深链是否命中（用于只在有 query 时才做特殊处理） */
export function hasDeepLink(deep) {
  return Boolean(deep && Object.keys(deep).length)
}

/** 预警页 tab query：low / over / expiring → 内部 key */
export const ALERT_TAB_QUERY = [
  { value: 'low', key: 'lowStock', label: '低库存' },
  { value: 'over', key: 'overStock', label: '超储' },
  { value: 'expiring', key: 'expiring', label: '临期' }
]

/** 预警 tab：只接受 low / over / expiring，其它忽略 */
export function queryAlertTab(value) {
  const text = String(value == null ? '' : value).trim().toLowerCase()
  const hit = ALERT_TAB_QUERY.find((item) => item.value === text)
  return hit ? hit.key : null
}
