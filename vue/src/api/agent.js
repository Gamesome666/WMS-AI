import { http } from '@/utils/request'

/**
 * AI Agent 服务（FastAPI · /api/agent，Vite 代理到 8000）
 *
 * 对话走 SSE，必须用 fetch + ReadableStream 手工解析（EventSource 不支持 POST），
 * 因此这里只导出完整 URL 常量，便于 chat.vue 直接 fetch。
 */
export const AGENT_CHAT_URL = '/api/agent/chat'

/** 团队编制 → [{ key, label, role, description, tools: [{ name, label, description }] }] */
export function getTeam() {
  return http.get('/agent/team')
}

/** 会话列表（按 update_time 倒序） */
export function getSessions(userId) {
  return http.get('/agent/sessions', { userId })
}

/** 新建会话 → { sessionId, title } */
export function createSession(data) {
  return http.post('/agent/sessions', data)
}

/** 删除（逻辑归档）会话 */
export function deleteSession(sessionId, userId) {
  return http.del(`/agent/sessions/${sessionId}`, { userId })
}

/** 历史消息（assistant 消息含 agentsUsed / toolCalls / durationMs） */
export function getMessages(sessionId) {
  return http.get(`/agent/sessions/${sessionId}/messages`)
}

/** 某条回答的执行步骤回放 */
export function getSteps(sessionId, messageId) {
  return http.get(`/agent/sessions/${sessionId}/steps`, { messageId })
}

export default {
  AGENT_CHAT_URL,
  getTeam,
  getSessions,
  createSession,
  deleteSession,
  getMessages,
  getSteps
}
