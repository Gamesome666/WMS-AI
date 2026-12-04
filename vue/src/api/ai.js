import { http } from '@/utils/request'

/** 大模型配置 /api/wms/ai/llm-config */
export const llmConfigApi = {
  list: () => http.get('/wms/ai/llm-config/list'),
  create: (data) => http.post('/wms/ai/llm-config', data),
  update: (data) => http.put('/wms/ai/llm-config', data),
  remove: (id) => http.del(`/wms/ai/llm-config/${id}`),
  activate: (id) => http.post(`/wms/ai/llm-config/${id}/activate`),
  test: (data) => http.post('/wms/ai/llm-config/test', data),
}

/** Agent / subagent 编排 /api/wms/ai/agent-config */
export const agentConfigApi = {
  list: () => http.get('/wms/ai/agent-config/list'),
  update: (data) => http.put('/wms/ai/agent-config', data),
  toggle: (key, enabled) => http.post(`/wms/ai/agent-config/${key}/toggle?enabled=${enabled ? 1 : 0}`),
  reset: (key) => http.post(`/wms/ai/agent-config/reset/${key}`),
}

/** AI 全局设置 /api/wms/ai/setting */
export const aiSettingApi = {
  list: () => http.get('/wms/ai/setting/list'),
  batch: (list) => http.put('/wms/ai/setting/batch', list),
}

/** 知识库（Python 服务，经 /agent/* 路径由 vite 代理到 8000） */
export const kbApi = {
  stats: () => http.get('/agent/kb/stats'),
  // 文档自助管理（L1）
  docs: () => http.get('/agent/kb/docs'),
  doc: (id) => http.get(`/agent/kb/docs/${id}`),
  createDoc: (data) => http.post('/agent/kb/docs', data),
  updateDoc: (id, data) => http.put(`/agent/kb/docs/${id}`, data),
  removeDoc: (id) => http.del(`/agent/kb/docs/${id}`),
  setDocStatus: (id, status) => http.post(`/agent/kb/docs/${id}/status`, { status }),
  reindexDoc: (id) => http.post(`/agent/kb/docs/${id}/reindex`),
  docChunks: (id) => http.get(`/agent/kb/docs/${id}/chunks`),
  upload: (formData) =>
    http.post('/agent/kb/upload', formData, { headers: { 'Content-Type': 'multipart/form-data' } }),
  rebuild: () => http.post('/agent/kb/rebuild'),
  search: (q, topK = 4) => http.get('/agent/kb/search', { q, topK }),
}

/** 自定义 Agent（L2-a：填表即新增专家） */
export const agentDefApi = {
  tools: () => http.get('/agent/agents/tools'),
  list: () => http.get('/agent/agents'),
  create: (data) => http.post('/agent/agents', data),
  update: (id, data) => http.put(`/agent/agents/${id}`, data),
  setStatus: (id, status) => http.post(`/agent/agents/${id}/status`, { status }),
  try: (id, question) => http.post(`/agent/agents/${id}/try`, { question }),
  remove: (id) => http.del(`/agent/agents/${id}`),
}

/** HTTP 工具（L2-b：把外部系统接口注册成专家可调用的工具） */
export const httpToolApi = {
  list: () => http.get('/agent/http-tools'),
  detail: (id) => http.get(`/agent/http-tools/${id}`),
  create: (data) => http.post('/agent/http-tools', data),
  update: (id, data) => http.put(`/agent/http-tools/${id}`, data),
  setStatus: (id, status) => http.post(`/agent/http-tools/${id}/status`, { status }),
  test: (id, args) => http.post(`/agent/http-tools/${id}/test`, { args }),
  remove: (id) => http.del(`/agent/http-tools/${id}`),
}
