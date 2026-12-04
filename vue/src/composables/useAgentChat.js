/**
 * useAgentChat —— AI 仓储助手会话内核
 *
 * 把原先散落在 views/agent/chat.vue 里的能力集中到一处，供整页聊天页
 * （views/agent/chat.vue）与全局浮窗（components/agent/AgentFloat.vue）共用：
 *
 *   - 会话列表：loadSessions / archiveSession / newSession
 *   - 消息列表：loadMessages(sid)（历史消息自带 references）
 *   - 流式对话：send(question)（fetch + ReadableStream 手写 SSE，非 EventSource）
 *   - 中断：stop()（AbortController）
 *   - 执行过程：stepsOf(message)（按 stepNo 排序）、loadSteps(message) 历史回放
 *
 * SSE 事件（docs/04-接口契约.md 10.2）：
 *   start / step / delta / references / done / error
 *
 * 约定：调用方负责把 scrollRef 绑到消息容器、把 handleScroll 绑到 @scroll，
 * 这样整页与浮窗都能复用自动滚动逻辑。
 */
import { computed, getCurrentInstance, nextTick, onBeforeUnmount, ref } from 'vue'
import { ElMessage } from 'element-plus'
import {
  AGENT_CHAT_URL,
  deleteSession,
  getMessages,
  getSessions,
  getSteps,
  getTeam
} from '@/api/agent'
import { getToken } from '@/utils/auth'
import { useUserStore } from '@/stores/user'

/** 空状态示例问题：四位专家各一条，整页与浮窗共用 */
export const AGENT_EXAMPLES = [
  '65W 充电器还有多少库存？',
  '查一下待审核的入库单',
  '近 7 天出入库趋势',
  '哪些商品快过期了'
]

/** 契约允许的跳转参数（docs/04-接口契约.md 10.2） */
const REFERENCE_QUERY_KEYS = ['keyword', 'orderNo', 'goodsId', 'warehouseId', 'status', 'source', 'tab']
/** 契约限制：最多 8 条引用 */
const REFERENCE_MAX = 8

/* ------------------------------ 纯函数工具 ------------------------------ */

let seed = 0
function uid(prefix = 'm') {
  seed += 1
  return `${prefix}-${Date.now()}-${seed}`
}

/** 兼容 data / data.list / data.records / data.messages 四种返回形状 */
export function unwrapList(data) {
  if (Array.isArray(data)) return data
  if (data && Array.isArray(data.list)) return data.list
  if (data && Array.isArray(data.records)) return data.records
  if (data && Array.isArray(data.messages)) return data.messages
  return []
}

export function formatTime(value) {
  if (!value) return ''
  const text = String(value)
  const date = new Date(text.includes('T') ? text : text.replace(' ', 'T'))
  if (Number.isNaN(date.getTime())) return text.slice(0, 16)
  const pad = (n) => String(n).padStart(2, '0')
  const today = new Date()
  const sameDay = date.toDateString() === today.toDateString()
  const time = `${pad(date.getHours())}:${pad(date.getMinutes())}`
  return sameDay ? time : `${date.getMonth() + 1}/${date.getDate()} ${time}`
}

export function formatDuration(value) {
  const number = Number(value)
  if (!Number.isFinite(number) || number < 0) return ''
  if (number < 1000) return `${Math.round(number)}ms`
  return `${(number / 1000).toFixed(1)}s`
}

export function truncate(text, max) {
  if (!text) return ''
  const value = String(text).replace(/\s+/g, ' ').trim()
  return value.length > max ? `${value.slice(0, max)}…` : value
}

/** 参与协同的专家个数（delegate 步骤去重） */
export function countAgents(steps) {
  const names = new Set()
  ;(steps || []).forEach((step) => {
    if (step && step.stepType === 'delegate' && (step.agentLabel || step.agentName)) {
      names.add(step.agentLabel || step.agentName)
    }
  })
  return names.size
}

/** 工具调用次数（优先统计 tool_end） */
export function countTools(steps) {
  const ended = (steps || []).filter((step) => step && step.stepType === 'tool_end').length
  if (ended) return ended
  return (steps || []).filter((step) => step && step.stepType === 'tool_start').length
}

/**
 * 折叠统计条文案：`已协同 N 位专家 · M 次工具调用 · 3.2s`
 * 只有耗时没有协同信息时退化为「用时 3.2s」，避免孤零零一个数字。
 */
export function summaryText(message) {
  if (!message) return '已完成执行'
  const steps = Array.isArray(message.steps) ? message.steps : []
  const agents = Number(message.agentsUsed || 0) || countAgents(steps)
  const tools = Number(message.toolCalls || 0) || countTools(steps)
  const parts = []
  if (agents > 0) parts.push(`已协同 ${agents} 位专家`)
  if (tools > 0) parts.push(`${tools} 次工具调用`)
  const duration =
    message.durationMs === null || message.durationMs === undefined
      ? ''
      : formatDuration(message.durationMs)
  if (duration) parts.push(duration)
  if (!parts.length) return '已完成执行'
  if (!agents && !tools) return `用时 ${duration}`
  return parts.join(' · ')
}

/** 引用项归一化：只保留契约内字段与 query 白名单，非法项直接丢弃 */
export function normalizeReference(raw) {
  if (!raw || typeof raw !== 'object') return null
  const path = typeof raw.path === 'string' ? raw.path.trim() : ''
  if (!path || !path.startsWith('/')) return null
  const label = String(raw.label || raw.name || path).trim()
  const query = {}
  const rawQuery = raw.query && typeof raw.query === 'object' ? raw.query : {}
  REFERENCE_QUERY_KEYS.forEach((key) => {
    const value = rawQuery[key]
    if (value === null || value === undefined || value === '') return
    query[key] = typeof value === 'number' || typeof value === 'boolean' ? value : String(value)
  })
  return {
    type: String(raw.type || 'link').trim() || 'link',
    label,
    path,
    query
  }
}

/** 引用列表归一化：按 path+query 去重、最多 8 条 */
export function normalizeReferences(list) {
  const out = []
  const seen = new Set()
  ;(Array.isArray(list) ? list : []).forEach((raw) => {
    const item = normalizeReference(raw)
    if (!item) return
    const key = `${item.path}|${JSON.stringify(item.query)}`
    if (seen.has(key)) return
    seen.add(key)
    if (out.length >= REFERENCE_MAX) return
    out.push(item)
  })
  return out
}

const STEP_TYPE_TEXT = {
  plan: '任务拆解',
  delegate: '专家分派',
  tool_start: '工具调用',
  tool_end: '工具完成',
  summary: '阶段总结',
  answer: '生成回答'
}

export function stepTypeText(step) {
  return STEP_TYPE_TEXT[step?.stepType] || '执行步骤'
}

/** 后端可能只把 delegate/tool_start 标为 running，后续步骤出现即视为该步骤已完成 */
export function stepStatus(step, steps) {
  if (!step) return 'success'
  if (step.status !== 'running') return step.status || 'success'
  const list = Array.isArray(steps) ? steps : []
  return list.some((item) => item && item.stepNo > step.stepNo) ? 'success' : 'running'
}

/* ------------------------------ 归一化 ------------------------------ */

function normalizeSession(raw) {
  const counts = [raw.messageCount, raw.msgCount, raw.count].filter((v) => typeof v === 'number')
  return {
    sessionId: raw.sessionId ?? raw.id ?? raw.session_id ?? '',
    title: raw.title || '未命名会话',
    messageCount: counts.length ? counts[0] : 0,
    updateTime: raw.updateTime || raw.update_time || raw.createTime || raw.create_time || ''
  }
}

function normalizeStep(raw) {
  return {
    stepNo: raw.stepNo ?? 0,
    stepType: raw.stepType || 'tool_start',
    agentName: raw.agentName || '',
    agentLabel: raw.agentLabel || '',
    toolName: raw.toolName || '',
    status: raw.status || 'success',
    title: raw.title || '',
    input: raw.input || '',
    summary: raw.summary || '',
    durationMs: typeof raw.durationMs === 'number' ? raw.durationMs : null
  }
}

function roleOf(raw) {
  if (raw.role === 'user') return 'user'
  if (raw.role) return 'assistant'
  return raw.messageType === 1 ? 'user' : 'assistant'
}

/** 历史消息：assistant 自带 references（后端已持久化 references_json） */
function normalizeHistoryMessage(raw) {
  const role = roleOf(raw)
  const duration = raw.durationMs ?? raw.duration_ms ?? null
  return {
    key: uid(),
    role,
    content: raw.content ?? raw.answer ?? raw.text ?? '',
    messageId: raw.messageId ?? raw.id ?? null,
    steps: [],
    references: role === 'assistant' ? normalizeReferences(raw.references) : [],
    expanded: false,
    streaming: false,
    stopped: false,
    error: '',
    historical: role === 'assistant',
    stepsLoading: false,
    agentsUsed: Number(raw.agentsUsed || 0),
    toolCalls: Number(raw.toolCalls || 0),
    durationMs: typeof duration === 'number' ? duration : null,
    startedAt: 0
  }
}

function createAssistantMessage() {
  return {
    key: uid(),
    role: 'assistant',
    content: '',
    messageId: null,
    steps: [],
    references: [],
    expanded: true,
    streaming: true,
    stopped: false,
    error: '',
    historical: false,
    stepsLoading: false,
    agentsUsed: 0,
    toolCalls: 0,
    durationMs: null,
    startedAt: Date.now()
  }
}

/* ------------------------------ 主入口 ------------------------------ */

export function useAgentChat(options = {}) {
  const userStore = useUserStore()

  const sessions = ref([])
  const sessionsLoading = ref(false)
  const currentSessionId = ref('')
  const messages = ref([])
  const streaming = ref(false)
  const team = ref([])
  const autoScroll = ref(true)
  const scrollRef = ref(null)

  let abortRef = null

  const userId = computed(() => userStore.user?.userId ?? null)
  const username = computed(() => userStore.user?.username || '')
  const activeSession = computed(
    () => sessions.value.find((session) => session.sessionId === currentSessionId.value) || null
  )
  /** 浮窗会话下拉只展示最近 10 个 */
  const recentSessions = computed(() => sessions.value.slice(0, 10))

  /* ------------------------------ 滚动 ------------------------------ */
  function scrollToBottom(force = false) {
    nextTick(() => {
      const el = scrollRef.value
      if (!el) return
      if (!force && !autoScroll.value) return
      el.scrollTop = el.scrollHeight
    })
  }

  function handleScroll() {
    const el = scrollRef.value
    if (!el) return
    autoScroll.value = el.scrollHeight - el.scrollTop - el.clientHeight < 120
  }

  /* ------------------------------ 执行步骤 ------------------------------ */
  function stepsOf(message) {
    const list = Array.isArray(message?.steps) ? message.steps.slice() : []
    return list.sort((a, b) => (a.stepNo || 0) - (b.stepNo || 0))
  }

  function upsertStep(message, raw) {
    const stepNo = raw.stepNo ?? message.steps.length + 1
    const payload = normalizeStep({ ...raw, stepNo, status: raw.status || 'running' })
    const existing = message.steps.find((step) => step.stepNo === stepNo)
    if (!existing) {
      message.steps.push(payload)
      message.steps.sort((a, b) => a.stepNo - b.stepNo)
      return
    }
    // 同一 stepNo 原地更新：running → success，不重复插入
    Object.keys(payload).forEach((key) => {
      const value = payload[key]
      if (key === 'durationMs') {
        if (value !== null) existing[key] = value
        return
      }
      if (value !== '' && value !== null && value !== undefined) existing[key] = value
    })
  }

  /** 流结束时收尾：残留 running 视为完成，补齐统计字段 */
  function finalizeMessage(message) {
    ;(message.steps || []).forEach((step) => {
      if (step.status === 'running') step.status = 'success'
    })
    if (!message.error && !message.stopped && !message.content) {
      message.content = '本次没有返回文本内容，请补充问题后重试。'
    }
    if (message.durationMs === null || message.durationMs === undefined) {
      message.durationMs = message.startedAt ? Date.now() - message.startedAt : null
    }
    if (!message.agentsUsed) message.agentsUsed = countAgents(message.steps)
    if (!message.toolCalls) message.toolCalls = countTools(message.steps)
    message.streaming = false
  }

  /* ------------------------------ SSE ------------------------------ */
  function applyEvent(event, data, message) {
    if (event === 'start') {
      if (data.assistantMessageId !== undefined && data.assistantMessageId !== null) {
        message.messageId = data.assistantMessageId
      }
      if (data.sessionId) {
        if (!currentSessionId.value) currentSessionId.value = data.sessionId
        if (!sessions.value.some((session) => session.sessionId === data.sessionId)) {
          sessions.value.unshift({
            sessionId: data.sessionId,
            title: data.title || '新对话',
            messageCount: 0,
            updateTime: new Date().toISOString()
          })
        }
      }
      if (data.title) {
        const target = sessions.value.find(
          (session) => session.sessionId === (data.sessionId || currentSessionId.value)
        )
        if (target) target.title = data.title
      }
      return
    }

    if (event === 'step') {
      upsertStep(message, data)
      scrollToBottom()
      return
    }

    if (event === 'delta') {
      const chunk = typeof data.text === 'string' ? data.text : ''
      if (chunk) message.content += chunk
      scrollToBottom()
      return
    }

    // 二期新增：可点击跳转的实体引用（done 之前发送，也可能是空数组）
    if (event === 'references') {
      const items = Array.isArray(data.items) ? data.items : Array.isArray(data) ? data : []
      const merged = normalizeReferences([...(message.references || []), ...items])
      message.references = merged
      scrollToBottom()
      return
    }

    if (event === 'done') {
      if (typeof data.answer === 'string' && data.answer) message.content = data.answer
      if (data.messageId !== undefined && data.messageId !== null) message.messageId = data.messageId
      if (typeof data.agentsUsed === 'number') message.agentsUsed = data.agentsUsed
      if (typeof data.toolCalls === 'number') message.toolCalls = data.toolCalls
      if (typeof data.durationMs === 'number') message.durationMs = data.durationMs
      if (Array.isArray(data.references) && data.references.length) {
        message.references = normalizeReferences([...(message.references || []), ...data.references])
      }
      message.streaming = false
      message.expanded = false
      finalizeMessage(message)
      scrollToBottom()
      return
    }

    if (event === 'error') {
      const reason = data.message || 'AI 服务返回错误'
      message.error = reason
      message.streaming = false
      ElMessage.error(reason)
    }
  }

  function handleFrame(raw, message) {
    const text = raw.trim()
    if (!text) return

    let event = 'message'
    const dataLines = []
    text.split('\n').forEach((line) => {
      if (!line || line.startsWith(':')) return
      const position = line.indexOf(':')
      const field = position === -1 ? line : line.slice(0, position)
      let value = position === -1 ? '' : line.slice(position + 1)
      if (value.startsWith(' ')) value = value.slice(1)
      if (field === 'event') event = value.trim()
      else if (field === 'data') dataLines.push(value)
    })

    if (!dataLines.length) return
    const dataText = dataLines.join('\n')
    let data = null
    try {
      data = JSON.parse(dataText)
    } catch (e) {
      data = { text: dataText }
    }
    if (!data || typeof data !== 'object') return
    applyEvent(event, data, message)
  }

  async function consumeStream(body, message) {
    const reader = body.getReader()
    const decoder = new TextDecoder('utf-8')
    let buffer = ''
    try {
      for (;;) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, '\n')
        let index = buffer.indexOf('\n\n')
        while (index !== -1) {
          const frame = buffer.slice(0, index)
          buffer = buffer.slice(index + 2)
          handleFrame(frame, message)
          index = buffer.indexOf('\n\n')
        }
      }
      buffer += decoder.decode()
      if (buffer.trim()) handleFrame(buffer, message)
    } finally {
      try {
        await reader.cancel()
      } catch (e) {
        // 连接已关闭时忽略
      }
    }
  }

  /* ------------------------------ 会话 ------------------------------ */
  async function loadTeam() {
    try {
      const data = await getTeam()
      team.value = unwrapList(data).map((member) => ({
        key: member.key,
        label: member.label,
        role: member.role,
        description: member.description || '',
        tools: Array.isArray(member.tools) ? member.tools : []
      }))
    } catch (e) {
      team.value = []
    }
    return team.value
  }

  async function loadSessions() {
    sessionsLoading.value = true
    try {
      const data = await getSessions(userId.value)
      sessions.value = unwrapList(data).map(normalizeSession).filter((item) => item.sessionId)
    } catch (e) {
      sessions.value = []
    } finally {
      sessionsLoading.value = false
    }
    return sessions.value
  }

  async function loadMessages(sessionId) {
    if (!sessionId) {
      currentSessionId.value = ''
      messages.value = []
      return messages.value
    }
    currentSessionId.value = sessionId
    messages.value = []
    autoScroll.value = true
    try {
      const data = await getMessages(sessionId)
      messages.value = unwrapList(data).map(normalizeHistoryMessage).filter((item) => item.role)
      scrollToBottom(true)
    } catch (e) {
      messages.value = []
    }
    return messages.value
  }

  function newSession() {
    if (streaming.value) {
      ElMessage.warning('当前回答还在进行中，请先停止')
      return false
    }
    currentSessionId.value = ''
    messages.value = []
    autoScroll.value = true
    return true
  }

  async function archiveSession(sessionId) {
    if (!sessionId) return false
    try {
      await deleteSession(sessionId, userId.value)
    } catch (e) {
      // 错误提示由 request 层处理
      return false
    }
    if (sessionId === currentSessionId.value) {
      currentSessionId.value = ''
      messages.value = []
    }
    await loadSessions()
    return true
  }

  /** 历史消息按需回放执行过程 */
  async function loadSteps(message) {
    if (!currentSessionId.value || !message || message.messageId === null || message.messageId === undefined) {
      ElMessage.info('该消息暂无可回放的执行过程')
      return false
    }
    message.stepsLoading = true
    try {
      const data = await getSteps(currentSessionId.value, message.messageId)
      message.steps = unwrapList(data).map(normalizeStep).sort((a, b) => a.stepNo - b.stepNo)
      message.expanded = true
      if (!message.agentsUsed) message.agentsUsed = countAgents(message.steps)
      if (!message.toolCalls) message.toolCalls = countTools(message.steps)
      return true
    } catch (e) {
      return false
    } finally {
      message.stepsLoading = false
    }
  }

  /* ------------------------------ 发送 ------------------------------ */
  async function send(question) {
    const text = String(question ?? '').trim()
    if (!text || streaming.value) return null
    if (!getToken()) {
      ElMessage.warning('登录状态已失效，请重新登录')
      return null
    }

    autoScroll.value = true
    messages.value.push({ key: uid('u'), role: 'user', content: text, references: [] })
    messages.value.push(createAssistantMessage())

    // push 后从数组取回响应式代理，后续增量修改才会触发视图更新
    const message = messages.value[messages.value.length - 1]
    streaming.value = true
    scrollToBottom(true)

    const controller = new AbortController()
    abortRef = controller

    try {
      const response = await fetch(AGENT_CHAT_URL, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Accept: 'text/event-stream',
          Authorization: `Bearer ${getToken()}`
        },
        body: JSON.stringify({
          sessionId: currentSessionId.value || null,
          userId: userId.value,
          username: username.value,
          question: text
        }),
        signal: controller.signal
      })

      if (!response.ok) {
        let detail = ''
        try {
          detail = await response.text()
        } catch (e) {
          detail = ''
        }
        throw new Error(`AI 服务返回 ${response.status}${detail ? `：${truncate(detail, 160)}` : ''}`)
      }
      if (!response.body) throw new Error('当前浏览器不支持流式响应')

      await consumeStream(response.body, message)
      finalizeMessage(message)
    } catch (error) {
      if (error && error.name === 'AbortError') {
        message.stopped = true
        finalizeMessage(message)
      } else {
        const reason = error?.message || '对话请求失败，请稍后重试'
        message.error = reason
        message.streaming = false
        ElMessage.error(reason)
      }
    } finally {
      streaming.value = false
      abortRef = null
      message.streaming = false
      scrollToBottom()
      // 会话标题 / 消息数由后端落库后刷新
      if (currentSessionId.value) loadSessions()
    }

    return message
  }

  function stop() {
    if (abortRef) abortRef.abort()
  }

  function dispose() {
    if (abortRef) {
      abortRef.abort()
      abortRef = null
    }
  }

  // 组件卸载时自动中断流，避免离开页面后还在写响应式状态
  if (getCurrentInstance() && options.autoDispose !== false) {
    onBeforeUnmount(dispose)
  }

  return {
    // 状态
    sessions,
    sessionsLoading,
    currentSessionId,
    messages,
    streaming,
    sending: streaming,
    team,
    autoScroll,
    scrollRef,
    activeSession,
    recentSessions,
    userId,
    username,
    examples: AGENT_EXAMPLES,
    // 会话
    loadTeam,
    loadSessions,
    loadMessages,
    newSession,
    archiveSession,
    loadSteps,
    // 对话
    send,
    stop,
    dispose,
    // 展示辅助
    stepsOf,
    scrollToBottom,
    handleScroll
  }
}

export default useAgentChat
