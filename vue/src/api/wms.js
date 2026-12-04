import { http } from '@/utils/request'

/**
 * WMS 业务接口（严格对齐 docs/04-接口契约.md 第 3~8 章）
 * 页面里只调这里的方法，不拼 URL。
 */

/**
 * AI 草稿数量：走 /page 且 source=ai，只取 1 条，读 total。
 * 列表页「⭐ AI 草稿」入口的角标就靠它，避免为统计单独开接口。
 */
async function countAiDrafts(url, params) {
  const data = await http.get(url, { ...(params || {}), pageNum: 1, pageSize: 1, source: 'ai' })
  const total = Number(data?.total)
  return Number.isFinite(total) ? total : 0
}

/* ------------------------------------------------------------------ 基础资料 */

/** 仓库 /api/wms/warehouse */
export const warehouseApi = {
  page: (params) => http.get('/wms/warehouse/page', params),
  list: () => http.get('/wms/warehouse/list'),
  detail: (id) => http.get(`/wms/warehouse/${id}`),
  save: (data) => http.post('/wms/warehouse', data),
  update: (data) => http.put('/wms/warehouse', data),
  remove: (id) => http.del(`/wms/warehouse/${id}`)
}

/** 库区 /api/wms/area */
export const areaApi = {
  page: (params) => http.get('/wms/area/page', params),
  list: (params) => http.get('/wms/area/list', params),
  detail: (id) => http.get(`/wms/area/${id}`),
  save: (data) => http.post('/wms/area', data),
  update: (data) => http.put('/wms/area', data),
  remove: (id) => http.del(`/wms/area/${id}`)
}

/** 库位 /api/wms/location */
export const locationApi = {
  page: (params) => http.get('/wms/location/page', params),
  list: (params) => http.get('/wms/location/list', params),
  detail: (id) => http.get(`/wms/location/${id}`),
  save: (data) => http.post('/wms/location', data),
  update: (data) => http.put('/wms/location', data),
  remove: (id) => http.del(`/wms/location/${id}`),
  // 单据明细选库位：[{id, code, label}]
  options: (warehouseId) => http.get('/wms/location/options', { warehouseId })
}

/** 商品分类 /api/wms/category */
export const categoryApi = {
  page: (params) => http.get('/wms/category/page', params),
  list: (params) => http.get('/wms/category/list', params),
  tree: () => http.get('/wms/category/tree'),
  detail: (id) => http.get(`/wms/category/${id}`),
  save: (data) => http.post('/wms/category', data),
  update: (data) => http.put('/wms/category', data),
  remove: (id) => http.del(`/wms/category/${id}`)
}

/** 商品 /api/wms/goods */
export const goodsApi = {
  page: (params) => http.get('/wms/goods/page', params),
  list: (params) => http.get('/wms/goods/list', params),
  detail: (id) => http.get(`/wms/goods/${id}`),
  save: (data) => http.post('/wms/goods', data),
  update: (data) => http.put('/wms/goods', data),
  remove: (id) => http.del(`/wms/goods/${id}`)
}

/** 供应商 /api/wms/supplier */
export const supplierApi = {
  page: (params) => http.get('/wms/supplier/page', params),
  list: () => http.get('/wms/supplier/list'),
  detail: (id) => http.get(`/wms/supplier/${id}`),
  save: (data) => http.post('/wms/supplier', data),
  update: (data) => http.put('/wms/supplier', data),
  remove: (id) => http.del(`/wms/supplier/${id}`)
}

/** 客户 /api/wms/customer */
export const customerApi = {
  page: (params) => http.get('/wms/customer/page', params),
  list: () => http.get('/wms/customer/list'),
  detail: (id) => http.get(`/wms/customer/${id}`),
  save: (data) => http.post('/wms/customer', data),
  update: (data) => http.put('/wms/customer', data),
  remove: (id) => http.del(`/wms/customer/${id}`)
}

/* ------------------------------------------------------------------ 单据 */

/**
 * 入库单 /api/wms/inbound
 * page 过滤参数：pageNum,pageSize,orderNo?,status?,warehouseId?,beginTime?,endTime?,source?
 * source = 'manual'（人工）/ 'ai'（AI 代建草稿），用于列表页「来源」筛选与 AI 草稿入口。
 */
export const inboundApi = {
  page: (params) => http.get('/wms/inbound/page', params),
  /** AI 草稿数量：source=ai 且只取 1 条，读 total */
  aiCount: (params) => countAiDrafts('/wms/inbound/page', params),
  detail: (id) => http.get(`/wms/inbound/${id}`),
  save: (data) => http.post('/wms/inbound', data),
  update: (id, data) => http.put(`/wms/inbound/${id}`, data),
  remove: (id) => http.del(`/wms/inbound/${id}`),
  submit: (id) => http.post(`/wms/inbound/${id}/submit`),
  audit: (id) => http.post(`/wms/inbound/${id}/audit`),
  voidOrder: (id) => http.post(`/wms/inbound/${id}/void`)
}

/**
 * 出库单 /api/wms/outbound
 * page 过滤参数与入库完全对称，同样支持 source（manual / ai）。
 */
export const outboundApi = {
  page: (params) => http.get('/wms/outbound/page', params),
  /** AI 草稿数量：source=ai 且只取 1 条，读 total */
  aiCount: (params) => countAiDrafts('/wms/outbound/page', params),
  detail: (id) => http.get(`/wms/outbound/${id}`),
  save: (data) => http.post('/wms/outbound', data),
  update: (id, data) => http.put(`/wms/outbound/${id}`, data),
  remove: (id) => http.del(`/wms/outbound/${id}`),
  submit: (id) => http.post(`/wms/outbound/${id}/submit`),
  audit: (id) => http.post(`/wms/outbound/${id}/audit`),
  voidOrder: (id) => http.post(`/wms/outbound/${id}/void`)
}

/* ------------------------------------------------------------------ 库存 */

/** 实时库存 /api/wms/stock */
export const stockApi = {
  page: (params) => http.get('/wms/stock/page', params),
  summary: (params) => http.get('/wms/stock/summary', params),
  detail: (id) => http.get(`/wms/stock/${id}`),
  flowPage: (params) => http.get('/wms/stock/flow/page', params)
}

/** 移库 /api/wms/transfer */
export const transferApi = {
  page: (params) => http.get('/wms/transfer/page', params),
  detail: (id) => http.get(`/wms/transfer/${id}`),
  save: (data) => http.post('/wms/transfer', data),
  update: (id, data) => http.put(`/wms/transfer/${id}`, data),
  audit: (id) => http.post(`/wms/transfer/${id}/audit`),
  voidOrder: (id) => http.post(`/wms/transfer/${id}/void`),
  remove: (id) => http.del(`/wms/transfer/${id}`)
}

/** 库存调整 /api/wms/adjust */
export const adjustApi = {
  page: (params) => http.get('/wms/adjust/page', params),
  detail: (id) => http.get(`/wms/adjust/${id}`),
  save: (data) => http.post('/wms/adjust', data),
  audit: (id) => http.post(`/wms/adjust/${id}/audit`),
  voidOrder: (id) => http.post(`/wms/adjust/${id}/void`)
}

/** 库存盘点 /api/wms/check */
export const checkApi = {
  page: (params) => http.get('/wms/check/page', params),
  detail: (id) => http.get(`/wms/check/${id}`),
  // {warehouseId, checkType, locationIds:[], remark} → 按库存快照生成明细
  save: (data) => http.post('/wms/check', data),
  // [{id, actualQty, remark}]
  saveDetail: (id, details) => http.post(`/wms/check/${id}/detail`, details),
  finish: (id) => http.post(`/wms/check/${id}/finish`),
  voidOrder: (id) => http.post(`/wms/check/${id}/void`)
}

/** 冻结 / 解冻 /api/wms/freeze */
export const freezeApi = {
  page: (params) => http.get('/wms/freeze/page', params),
  save: (data) => http.post('/wms/freeze', data),
  unfreeze: (id) => http.post(`/wms/freeze/${id}/unfreeze`)
}

/* ------------------------------------------------------------------ 预警 */

/** 预警 /api/wms/alert */
export const alertApi = {
  lowStock: (params) => http.get('/wms/alert/low-stock', params),
  overStock: (params) => http.get('/wms/alert/over-stock', params),
  expiring: (params) => http.get('/wms/alert/expiring', params),
  summary: () => http.get('/wms/alert/summary')
}
