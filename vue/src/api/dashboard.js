import { http } from '@/utils/request'

/**
 * 数据看板（Java · /api/wms/dashboard）
 */

/** 核心指标总览 */
export function getOverview() {
  return http.get('/wms/dashboard/overview')
}

/** 出入库趋势 → [{ date, inboundQty, outboundQty, inboundAmount, outboundAmount }] */
export function getTrend(days = 7) {
  return http.get('/wms/dashboard/trend', { days })
}

/** 分类库存结构 → [{ categoryName, qty, amount }] */
export function getCategoryStock() {
  return http.get('/wms/dashboard/category-stock')
}

/** 各仓库存 → [{ warehouseName, qty, amount }] */
export function getWarehouseStock() {
  return http.get('/wms/dashboard/warehouse-stock')
}

/** 待办统计 → { pendingInbound, pendingOutbound, adjustPending, transferPending, checkRunning, freezeActive } */
export function getTodo() {
  return http.get('/wms/dashboard/todo')
}

/** 最近库存流水 */
export function getRecentFlow(limit = 10) {
  return http.get('/wms/dashboard/recent-flow', { limit })
}

export default {
  getOverview,
  getTrend,
  getCategoryStock,
  getWarehouseStock,
  getTodo,
  getRecentFlow
}
