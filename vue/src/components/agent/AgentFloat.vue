<template>
  <div v-if="visible" class="agent-float-root">
    <!-- 悬浮球 -->
    <transition name="float-pop">
      <button
        v-show="!open"
        type="button"
        class="float-ball cursor-pointer select-none"
        aria-label="打开 AI 仓储助手"
        title="AI 仓储助手"
        @click="openPanel"
      >
        <el-icon :size="26"><Cpu /></el-icon>
        <span class="ball-ring" />
        <span v-if="unread" class="ball-dot" />
      </button>
    </transition>

    <!-- 助手面板 -->
    <transition name="float-panel">
      <section
        v-show="open"
        ref="panelRef"
        class="float-panel"
        :style="panelStyle"
        @mousedown.stop
      >
        <!-- 标题栏（可拖动） -->
        <header class="float-head select-none" @mousedown="startDrag">
          <div class="head-brand">
            <div class="head-mark">
              <el-icon :size="15"><Cpu /></el-icon>
            </div>
            <div class="head-text">
              <span class="head-title truncate">AI 仓储助手</span>
              <span class="head-sub">
                <span class="status-dot" />
                <span>{{ headSub }}</span>
              </span>
            </div>
          </div>
          <div class="head-tools">
            <button type="button" class="head-btn" :title="`切换尺寸（当前${sizeLabel}）`" @click="cycleSize">
              <el-icon><FullScreen /></el-icon>
              <span class="size-label">{{ sizeLabel }}</span>
            </button>
            <button type="button" class="head-btn" title="打开整页聊天" @click="goFullPage">
              <el-icon><Position /></el-icon>
            </button>
            <button type="button" class="head-btn" title="收起（保留会话）" @click="collapse">
              <el-icon><Minus /></el-icon>
            </button>
            <button type="button" class="head-btn" title="关闭（保留会话）" @click="collapse">
              <el-icon><Close /></el-icon>
            </button>
          </div>
        </header>

        <!-- 会话栏 -->
        <div class="float-sessions">
          <el-select
            :model-value="currentSessionId"
            size="small"
            class="session-select"
            placeholder="新对话"
            :teleported="true"
            @update:model-value="onSelectSession"
          >
            <el-option v-for="item in recentSessions" :key="item.sessionId" :label="item.title" :value="item.sessionId" />
          </el-select>
          <button type="button" class="session-btn" title="新建对话" @click="startNewSession">
            <el-icon><Plus /></el-icon>
          </button>
          <button type="button" class="session-btn" title="刷新会话" @click="refreshSessions">
            <el-icon><Refresh /></el-icon>
          </button>
        </div>

        <!-- 消息区 -->
        <div ref="scrollRef" class="float-body" @scroll="handleScroll">
          <!-- 空状态 -->
          <div v-if="!messages.length" class="float-empty">
            <div class="empty-logo">
              <el-icon :size="22"><Cpu /></el-icon>
            </div>
            <p class="empty-title">有什么仓储问题，直接问我</p>
            <p class="empty-desc">调度主管会拆解问题，分派库存 / 单据 / 预警 / 统计专家协同回答，答案里的实体可以一键跳转。</p>
            <div class="empty-examples">
              <button
                v-for="example in examples"
                :key="example"
                type="button"
                class="example-item"
                :disabled="streaming"
                @click="askExample(example)"
              >
                <el-icon><ChatDotRound /></el-icon>
                <span>{{ example }}</span>
              </button>
            </div>
          </div>

          <!-- 消息列表 -->
          <template v-else>
            <AgentMessage
              v-for="message in messages"
              :key="message.key"
              :message="message"
              :streaming="Boolean(message.streaming)"
              compact
              @replay="loadSteps"
              @navigate="onReferenceNavigate"
            />
          </template>
        </div>

        <!-- 输入区 -->
        <footer class="float-input">
          <div class="input-box">
            <textarea
              ref="textareaRef"
              v-model="input"
              class="input-area"
              rows="1"
              :disabled="streaming"
              placeholder="问点什么，例如：65W 充电器还有多少库存？"
              @keydown="onKeydown"
              @compositionstart="composing = true"
              @compositionend="composing = false"
            />
            <div class="input-buttons">
              <button v-if="streaming" type="button" class="act-btn stop" title="停止生成" @click="stop">
                <el-icon><VideoPause /></el-icon>
              </button>
              <button
                type="button"
                class="act-btn send"
                :disabled="!canSend"
                :title="streaming ? '回答中…' : '发送（Enter）'"
                @click="submit"
              >
                <el-icon><Promotion /></el-icon>
              </button>
            </div>
          </div>
        </footer>

        <!-- 右下角拖拽缩放 -->
        <span class="float-resize" title="拖拽调整大小" @mousedown.prevent.stop="startResize" />
      </section>
    </transition>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getToken } from '@/utils/auth'
import { useUserStore } from '@/stores/user'
import { useAgentChat } from '@/composables/useAgentChat'
import AgentMessage from './AgentMessage.vue'

defineOptions({ name: 'AgentFloat' })

/** 这三类页面不展示浮窗：登录页、整页聊天页、404 */
const HIDDEN_PATHS = ['/login', '/agent/chat', '/404']

/** 三档尺寸 */
const PRESETS = [
  { key: 'sm', label: '小', w: 360, h: 460 },
  { key: 'md', label: '中', w: 420, h: 600 },
  { key: 'lg', label: '大', w: 560, h: 760 }
]

/** 与视口边缘的最小间距；右侧给滚动条留 16px（滚动条本身 8px） */
const EDGE = 8
const RIGHT_GAP = 24
const BOTTOM_GAP = 24
const MIN_W = 320
const MIN_H = 380

const STORAGE_POS = 'wms.agent.float.position'
const STORAGE_SIZE = 'wms.agent.float.size'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

const {
  sessions,
  currentSessionId,
  messages,
  streaming,
  recentSessions,
  examples,
  scrollRef,
  loadSessions,
  loadMessages,
  newSession,
  loadSteps,
  send,
  stop,
  handleScroll,
  scrollToBottom
} = useAgentChat()

/* ------------------------------ 显隐 ------------------------------ */
const open = ref(false)
const unread = ref(false)

const visible = computed(() => {
  if (HIDDEN_PATHS.includes(route.path)) return false
  return Boolean(userStore.token || getToken())
})

const canSend = computed(() => !streaming.value && input.value.trim().length > 0)
const headSub = computed(() => {
  if (streaming.value) return '正在协同执行'
  if (messages.value.length) return `本轮 ${messages.value.length} 条消息`
  return '随时可以提问'
})

/* ------------------------------ 尺寸 / 位置 ------------------------------ */
const viewport = ref({ w: window.innerWidth, h: window.innerHeight })
const sizeIndex = ref(1)
const customSize = ref(null)
const pos = ref({ x: null, y: null })
const panelRef = ref(null)

const activePreset = computed(() => PRESETS[sizeIndex.value] || PRESETS[1])
const sizeLabel = computed(() => activePreset.value.label)

const size = computed(() => {
  const base = customSize.value || { w: activePreset.value.w, h: activePreset.value.h }
  return {
    w: Math.min(base.w, Math.max(MIN_W, viewport.value.w - 2 * EDGE)),
    h: Math.min(base.h, Math.max(MIN_H, viewport.value.h - 2 * EDGE))
  }
})

const panelStyle = computed(() => {
  const style = { width: `${size.value.w}px`, height: `${size.value.h}px` }
  if (pos.value.x === null || pos.value.y === null) {
    // 尚未拖动过：贴右下角，右侧给滚动条留 16px
    style.right = `${RIGHT_GAP}px`
    style.bottom = `${BOTTOM_GAP}px`
    return style
  }
  style.left = `${pos.value.x}px`
  style.top = `${pos.value.y}px`
  return style
})

function clamp(value, min, max) {
  return Math.min(Math.max(value, min), Math.max(min, max))
}

/** 未手动拖动时贴右下角 */
function defaultPosition() {
  const { w, h } = size.value
  return {
    x: Math.max(EDGE, viewport.value.w - w - RIGHT_GAP),
    y: Math.max(EDGE, viewport.value.h - h - BOTTOM_GAP)
  }
}

function clampPosition(value) {
  const { w, h } = size.value
  return {
    x: clamp(value.x, EDGE, viewport.value.w - w - EDGE),
    y: clamp(value.y, EDGE, viewport.value.h - h - EDGE)
  }
}

function ensurePosition() {
  const base = pos.value.x === null ? defaultPosition() : pos.value
  pos.value = clampPosition(base)
}

function persistPosition() {
  try {
    if (pos.value.x === null) localStorage.removeItem(STORAGE_POS)
    else localStorage.setItem(STORAGE_POS, JSON.stringify(pos.value))
  } catch (e) {
    // 隐私模式下 localStorage 可能不可用，忽略
  }
}

function persistSize() {
  try {
    if (customSize.value) localStorage.setItem(STORAGE_SIZE, JSON.stringify(customSize.value))
    else localStorage.removeItem(STORAGE_SIZE)
  } catch (e) {
    // 同上
  }
}

function restoreLayout() {
  try {
    const rawPos = localStorage.getItem(STORAGE_POS)
    if (rawPos) {
      const value = JSON.parse(rawPos)
      if (value && Number.isFinite(value.x) && Number.isFinite(value.y)) pos.value = { x: value.x, y: value.y }
    }
    const rawSize = localStorage.getItem(STORAGE_SIZE)
    if (rawSize) {
      const value = JSON.parse(rawSize)
      if (value && Number.isFinite(value.w) && Number.isFinite(value.h)) customSize.value = value
    }
  } catch (e) {
    pos.value = { x: null, y: null }
    customSize.value = null
  }
}

function cycleSize() {
  if (customSize.value) {
    // 自定义尺寸后先回到预设
    customSize.value = null
    sizeIndex.value = (sizeIndex.value + 1) % PRESETS.length
  } else {
    sizeIndex.value = (sizeIndex.value + 1) % PRESETS.length
  }
  persistSize()
  nextTick(ensurePosition)
  nextTick(() => persistPosition())
}

function onViewportResize() {
  viewport.value = { w: window.innerWidth, h: window.innerHeight }
  if (pos.value.x !== null) ensurePosition()
}

/* ------------------------------ 拖动 ------------------------------ */
let dragState = null
let resizeState = null

function startDrag(event) {
  if (event.button !== 0) return
  const target = event.target instanceof Element ? event.target : null
  if (target && target.closest('button, .el-select, .no-drag')) return
  ensurePosition()
  dragState = { x: event.clientX, y: event.clientY, origin: { ...pos.value } }
  window.addEventListener('mousemove', onDragMove)
  window.addEventListener('mouseup', endDrag)
  document.body.style.userSelect = 'none'
}

function onDragMove(event) {
  if (!dragState) return
  pos.value = clampPosition({
    x: dragState.origin.x + (event.clientX - dragState.x),
    y: dragState.origin.y + (event.clientY - dragState.y)
  })
}

function endDrag() {
  if (dragState) {
    dragState = null
    persistPosition()
  }
  window.removeEventListener('mousemove', onDragMove)
  window.removeEventListener('mouseup', endDrag)
  document.body.style.userSelect = ''
}

function startResize(event) {
  if (event.button !== 0) return
  resizeState = {
    x: event.clientX,
    y: event.clientY,
    w: size.value.w,
    h: size.value.h,
    origin: { ...pos.value }
  }
  window.addEventListener('mousemove', onResizeMove)
  window.addEventListener('mouseup', endResize)
  document.body.style.userSelect = 'none'
}

function onResizeMove(event) {
  if (!resizeState) return
  const w = clamp(resizeState.w + (event.clientX - resizeState.x), MIN_W, viewport.value.w - 2 * EDGE)
  const h = clamp(resizeState.h + (event.clientY - resizeState.y), MIN_H, viewport.value.h - 2 * EDGE)
  customSize.value = { w, h }
  ensurePosition()
}

function endResize() {
  if (resizeState) {
    resizeState = null
    persistSize()
    persistPosition()
  }
  window.removeEventListener('mousemove', onResizeMove)
  window.removeEventListener('mouseup', endResize)
  document.body.style.userSelect = ''
}

/* ------------------------------ 交互 ------------------------------ */
const input = ref('')
const composing = ref(false)
const textareaRef = ref(null)
let sessionsLoaded = false

async function openPanel() {
  open.value = true
  unread.value = false
  if (!pos.value.x) ensurePosition()
  if (!sessionsLoaded) {
    sessionsLoaded = true
    await loadSessions()
    // 默认接着最近一个会话，避免每次打开都是空的
    if (!currentSessionId.value && sessions.value.length) {
      await loadMessages(sessions.value[0].sessionId)
    }
  }
  await nextTick()
  scrollToBottom(true)
  textareaRef.value?.focus()
}

function collapse() {
  open.value = false
}

function goFullPage() {
  open.value = false
  router.push('/agent/chat')
}

async function refreshSessions() {
  await loadSessions()
}

async function onSelectSession(sessionId) {
  if (!sessionId || sessionId === currentSessionId.value) return
  if (streaming.value) return
  await loadMessages(sessionId)
  await nextTick()
  scrollToBottom(true)
}

function startNewSession() {
  if (!newSession()) return
  nextTick(() => textareaRef.value?.focus())
}

function submit() {
  const text = input.value.trim()
  if (!text || streaming.value) return
  input.value = ''
  send(text)
}

function askExample(example) {
  if (streaming.value) return
  send(example)
}

function onKeydown(event) {
  if (event.key !== 'Enter' || event.shiftKey) return
  if (composing.value || event.isComposing || event.keyCode === 229) return
  event.preventDefault()
  submit()
}

/** 引用跳转后自动最小化浮窗，避免挡住目标页 */
function onReferenceNavigate() {
  collapse()
}

function onEscape(event) {
  if (event.key === 'Escape' && open.value) collapse()
}

/* ------------------------------ 初始化布局 ------------------------------ */
restoreLayout()
ensurePosition()

/* ------------------------------ 生命周期 ------------------------------ */
watch(streaming, (value, previous) => {
  if (previous && !value && !open.value) unread.value = true
})

watch(open, (value) => {
  if (value) {
    window.addEventListener('keydown', onEscape)
  } else {
    window.removeEventListener('keydown', onEscape)
  }
})

/** 切到隐藏路由时收起，避免回到该页时突然弹出 */
watch(
  () => route.path,
  (path) => {
    if (HIDDEN_PATHS.includes(path)) open.value = false
  }
)

onMounted(() => {
  restoreLayout()
  viewport.value = { w: window.innerWidth, h: window.innerHeight }
  ensurePosition()
  window.addEventListener('resize', onViewportResize)
})
onBeforeUnmount(() => {
  endDrag()
  endResize()
  window.removeEventListener('resize', onViewportResize)
  window.removeEventListener('keydown', onEscape)
})
</script>

<style scoped>
/* ------------------------------ 悬浮球 ------------------------------ */
.float-ball {
  position: fixed;
  right: 24px;
  bottom: 24px;
  z-index: 1600;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 56px;
  height: 56px;
  border: none;
  border-radius: 50%;
  color: #fff;
  background: linear-gradient(135deg, #3b82f6, #2563eb 45%, #1d4ed8);
  box-shadow: 0 10px 24px rgba(37, 99, 235, 0.42), 0 2px 6px rgba(15, 23, 42, 0.18);
  transition: transform 0.18s ease, box-shadow 0.18s ease;
}
.float-ball:hover {
  transform: scale(1.07);
  box-shadow: 0 14px 30px rgba(37, 99, 235, 0.5), 0 3px 8px rgba(15, 23, 42, 0.2);
}
.float-ball:active {
  transform: scale(0.98);
}
.ball-ring {
  position: absolute;
  inset: -5px;
  border-radius: 50%;
  border: 1px solid rgba(37, 99, 235, 0.35);
  pointer-events: none;
}
.ball-dot {
  position: absolute;
  top: 5px;
  right: 5px;
  width: 11px;
  height: 11px;
  border-radius: 50%;
  background: #ef4444;
  border: 2px solid #fff;
  box-sizing: content-box;
}

/* ------------------------------ 面板 ------------------------------ */
.float-panel {
  position: fixed;
  z-index: 1600;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  background: #f7f9fc;
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  box-shadow: 0 18px 48px rgba(15, 23, 42, 0.22), 0 4px 12px rgba(15, 23, 42, 0.08);
}
.float-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  height: 48px;
  padding: 0 8px 0 12px;
  background: linear-gradient(135deg, #1e3a8a, #2563eb);
  color: #fff;
  cursor: move;
  flex-shrink: 0;
}
.head-brand {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}
.head-mark {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.18);
  flex-shrink: 0;
}
.head-text {
  display: flex;
  flex-direction: column;
  min-width: 0;
  line-height: 1.25;
}
.head-title {
  font-size: 13px;
  font-weight: 600;
  color: #fff;
}
.head-sub {
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 10.5px;
  color: rgba(219, 234, 254, 0.85);
}
.status-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: #4ade80;
  box-shadow: 0 0 5px rgba(74, 222, 128, 0.9);
}
.head-tools {
  display: flex;
  align-items: center;
  gap: 2px;
  flex-shrink: 0;
}
.head-btn {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  height: 26px;
  padding: 0 6px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: rgba(255, 255, 255, 0.86);
  font-size: 11px;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease;
}
.head-btn:hover {
  background: rgba(255, 255, 255, 0.16);
  color: #fff;
}
.size-label {
  font-size: 10.5px;
}

/* 会话栏 */
.float-sessions {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 10px;
  background: #fff;
  border-bottom: 1px solid #eef2f7;
  flex-shrink: 0;
}
.session-select {
  flex: 1;
  min-width: 0;
}
.session-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  border: 1px solid #e2e8f0;
  border-radius: 7px;
  background: #fff;
  color: #64748b;
  cursor: pointer;
  transition: all 0.15s ease;
  flex-shrink: 0;
}
.session-btn:hover {
  color: #2563eb;
  border-color: #bfdbfe;
  background: #eff6ff;
}

/* 消息区 */
.float-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  overflow-x: hidden;
  padding: 12px 12px 4px;
  scroll-behavior: smooth;
}

.float-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  padding: 12px 4px 6px;
}
.empty-logo {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  border-radius: 13px;
  background: linear-gradient(135deg, #2563eb, #1d4ed8);
  color: #fff;
  box-shadow: 0 8px 18px rgba(37, 99, 235, 0.28);
}
.empty-title {
  margin: 12px 0 0;
  font-size: 14px;
  font-weight: 600;
  color: #0f172a;
}
.empty-desc {
  margin: 6px 0 0;
  font-size: 11.5px;
  line-height: 1.7;
  color: #94a3b8;
}
.empty-examples {
  display: flex;
  flex-direction: column;
  gap: 6px;
  width: 100%;
  margin-top: 12px;
}
.example-item {
  display: flex;
  align-items: center;
  gap: 7px;
  width: 100%;
  padding: 8px 10px;
  font-size: 12px;
  color: #334155;
  background: #fff;
  border: 1px solid #eef2f7;
  border-radius: 8px;
  cursor: pointer;
  text-align: left;
  transition: all 0.15s ease;
}
.example-item:hover:not(:disabled) {
  background: #eff6ff;
  border-color: #bfdbfe;
  color: #1d4ed8;
}
.example-item:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
.example-item .el-icon {
  color: #2563eb;
  flex-shrink: 0;
}

/* 输入区 */
.float-input {
  flex-shrink: 0;
  padding: 8px 10px 10px;
  background: #fff;
  border-top: 1px solid #eef2f7;
}
.input-box {
  display: flex;
  align-items: flex-end;
  gap: 6px;
  padding: 6px 6px 6px 10px;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  background: #fff;
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}
.input-box:focus-within {
  border-color: #bfdbfe;
  box-shadow: 0 3px 12px rgba(37, 99, 235, 0.1);
}
.input-area {
  flex: 1;
  min-width: 0;
  min-height: 30px;
  max-height: 96px;
  padding: 4px 0;
  border: none;
  outline: none;
  resize: none;
  font-size: 12.5px;
  line-height: 1.6;
  color: #1e293b;
  background: transparent;
  font-family: inherit;
}
.input-area::placeholder {
  color: #b6c2d2;
}
.input-area:disabled {
  color: #94a3b8;
  cursor: not-allowed;
}
.input-buttons {
  display: flex;
  align-items: center;
  gap: 4px;
  flex-shrink: 0;
}
.act-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border: none;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.15s ease;
}
.act-btn.send {
  background: linear-gradient(135deg, #3b82f6, #2563eb);
  color: #fff;
}
.act-btn.send:hover:not(:disabled) {
  background: linear-gradient(135deg, #2563eb, #1d4ed8);
}
.act-btn.send:disabled {
  background: #e2e8f0;
  color: #94a3b8;
  cursor: not-allowed;
}
.act-btn.stop {
  background: #fef2f2;
  color: #dc2626;
}
.act-btn.stop:hover {
  background: #fee2e2;
}

/* 拖拽缩放热区 */
.float-resize {
  position: absolute;
  right: 0;
  bottom: 0;
  width: 14px;
  height: 14px;
  cursor: nwse-resize;
  background: linear-gradient(
    135deg,
    transparent 0 45%,
    rgba(148, 163, 184, 0.7) 45% 55%,
    transparent 55% 70%,
    rgba(148, 163, 184, 0.7) 70% 80%,
    transparent 80%
  );
  border-bottom-right-radius: 14px;
}

/* ------------------------------ 过渡 ------------------------------ */
.float-pop-enter-active,
.float-pop-leave-active {
  transition: opacity 0.16s ease, transform 0.16s ease;
}
.float-pop-enter-from,
.float-pop-leave-to {
  opacity: 0;
  transform: scale(0.85);
}
.float-panel-enter-active,
.float-panel-leave-active {
  transition: opacity 0.18s ease, transform 0.18s ease;
}
.float-panel-enter-from,
.float-panel-leave-to {
  opacity: 0;
  transform: translateY(10px) scale(0.98);
}

@media (max-width: 640px) {
  .float-ball {
    right: 16px;
    bottom: 16px;
  }
}
</style>
