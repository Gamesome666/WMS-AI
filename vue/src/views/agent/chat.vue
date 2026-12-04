<template>
  <div class="agent-page">
    <!-- 左侧会话列表 -->
    <aside class="agent-side">
      <div class="side-brand">
        <div class="brand-mark">
          <el-icon :size="18"><Cpu /></el-icon>
        </div>
        <div class="brand-text">
          <span class="brand-title">AI 仓储助手</span>
          <span class="brand-sub">多 Agent 协同</span>
        </div>
      </div>

      <div class="side-actions">
        <el-button type="primary" class="new-btn" @click="startNewSession">
          <el-icon><Plus /></el-icon>
          <span>新建对话</span>
        </el-button>
      </div>

      <div v-loading="sessionsLoading" class="side-list">
        <div v-if="!sessions.length && !sessionsLoading" class="side-empty">
          <el-icon><ChatLineSquare /></el-icon>
          <span>还没有历史会话</span>
          <span class="side-empty-tip">发出第一条提问会自动创建</span>
        </div>
        <button
          v-for="session in sessions"
          :key="session.sessionId"
          type="button"
          class="side-item"
          :class="{ active: session.sessionId === currentSessionId }"
          @click="selectSession(session.sessionId)"
        >
          <div class="side-item-main">
            <span class="side-item-title">{{ session.title || '未命名会话' }}</span>
            <span class="side-item-meta">
              {{ formatTime(session.updateTime) }} · {{ session.messageCount }} 条消息
            </span>
          </div>
          <el-icon class="side-item-del" title="归档会话" @click.stop="removeSession(session)">
            <Delete />
          </el-icon>
        </button>
      </div>

      <div class="side-foot">
        <el-button text class="back-link" @click="goHome">
          <el-icon><Back /></el-icon>
          <span>{{ userStore.isPortal ? '返回工作台' : '返回控制台' }}</span>
        </el-button>
        <span class="side-user">{{ userStore.displayName }}</span>
      </div>
    </aside>

    <!-- 右侧对话区 -->
    <section class="agent-main">
      <header class="chat-head">
        <div class="chat-head-left">
          <div class="chat-title">{{ activeSession?.title || '新对话' }}</div>
          <div class="chat-sub">
            <span class="status-dot" />
            <span>{{ headSub }}</span>
          </div>
        </div>
        <div class="chat-head-right">
          <el-popover placement="bottom-end" :width="320" trigger="click">
            <template #reference>
              <el-button text class="head-btn">
                <el-icon><UserFilled /></el-icon>
                <span>专家团队 {{ team.length || '' }}</span>
              </el-button>
            </template>
            <div class="team-panel">
              <div class="team-panel-title">AI 团队编制</div>
              <div v-if="!team.length" class="team-panel-empty">团队信息加载中或暂不可用</div>
              <div v-for="member in team" :key="member.key" class="team-row">
                <span class="team-role" :class="member.role === 'manager' ? 'manager' : 'worker'">
                  {{ member.role === 'manager' ? '主管' : '专家' }}
                </span>
                <div class="team-info">
                  <span class="team-name">{{ member.label || member.key }}</span>
                  <span class="team-desc">{{ member.description }}</span>
                </div>
                <span class="team-tools">{{ (member.tools || []).length }} 工具</span>
              </div>
            </div>
          </el-popover>
          <el-button text class="head-btn" @click="startNewSession">
            <el-icon><Plus /></el-icon>
            <span>新建</span>
          </el-button>
        </div>
      </header>

      <div ref="scrollRef" class="chat-body" @scroll="handleScroll">
        <!-- 空状态：团队编制 + 示例问题 -->
        <div v-if="!messages.length" class="chat-empty">
          <div class="empty-hero">
            <div class="empty-logo">
              <el-icon :size="26"><Cpu /></el-icon>
            </div>
            <h1 class="empty-title">有什么仓储问题，直接问我</h1>
            <p class="empty-desc">
              调度主管会理解你的意图，并按需分派库存查询、单据管理、预警分析、统计分析四位专家协同完成。
            </p>
          </div>

          <div v-if="team.length" class="team-cards">
            <div v-for="member in team" :key="member.key" class="team-card">
              <div class="team-card-head">
                <span class="team-card-name">{{ member.label || member.key }}</span>
                <el-tag size="small" effect="plain" :type="member.role === 'manager' ? 'primary' : 'info'">
                  {{ member.role === 'manager' ? '调度主管' : '专家' }}
                </el-tag>
              </div>
              <p class="team-card-desc">{{ member.description || '暂无描述' }}</p>
              <div v-if="(member.tools || []).length" class="team-card-tools">
                <el-tag
                  v-for="tool in member.tools"
                  :key="tool.name"
                  size="small"
                  type="info"
                  effect="plain"
                >
                  {{ tool.label || tool.name }}
                </el-tag>
              </div>
            </div>
          </div>

          <div class="examples">
            <div class="examples-title">试着这样问</div>
            <div class="example-list">
              <button
                v-for="example in examples"
                :key="example"
                type="button"
                class="example-item"
                :disabled="streaming"
                @click="ask(example)"
              >
                <el-icon><ChatDotRound /></el-icon>
                <span>{{ example }}</span>
              </button>
            </div>
          </div>
        </div>

        <!-- 消息列表 -->
        <div v-else class="chat-list">
          <AgentMessage
            v-for="message in messages"
            :key="message.key"
            :message="message"
            :streaming="Boolean(message.streaming)"
            @replay="onReplay"
          />
        </div>
      </div>

      <transition name="fade">
        <button v-if="!autoScroll && messages.length" type="button" class="to-bottom" @click="scrollToBottom(true)">
          <el-icon><Bottom /></el-icon>
        </button>
      </transition>

      <!-- 输入区 -->
      <footer class="chat-input">
        <div class="input-box">
          <textarea
            ref="textareaRef"
            v-model="input"
            class="input-area"
            rows="2"
            :disabled="streaming"
            placeholder="描述你的仓储问题，例如：中央仓的充电器还够不够？不够给补货建议"
            @keydown="onKeydown"
            @compositionstart="composing = true"
            @compositionend="composing = false"
          />
          <div class="input-bar">
            <span class="input-hint">Enter 发送 · Shift + Enter 换行</span>
            <div class="input-buttons">
              <el-button v-if="streaming" @click="stop">
                <el-icon><VideoPause /></el-icon>
                <span>停止</span>
              </el-button>
              <el-button type="primary" :disabled="!canSend" @click="submit">
                <el-icon v-if="!streaming"><Promotion /></el-icon>
                <span>{{ streaming ? '回答中…' : '发送' }}</span>
              </el-button>
            </div>
          </div>
        </div>
      </footer>
    </section>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { resolveLandingPath } from '@/router'
import { useUserStore } from '@/stores/user'
import { formatTime, useAgentChat } from '@/composables/useAgentChat'
import AgentMessage from '@/components/agent/AgentMessage.vue'

defineOptions({ name: 'AgentChat' })

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

const {
  sessions,
  sessionsLoading,
  currentSessionId,
  messages,
  streaming,
  team,
  autoScroll,
  scrollRef,
  activeSession,
  examples,
  loadTeam,
  loadSessions,
  loadMessages,
  newSession,
  archiveSession,
  loadSteps,
  send,
  stop,
  scrollToBottom,
  handleScroll
} = useAgentChat()

const input = ref('')
const composing = ref(false)
const textareaRef = ref(null)

const canSend = computed(() => !streaming.value && input.value.trim().length > 0)
const headSub = computed(() => {
  if (streaming.value) return '正在协同执行，可随时停止'
  if (messages.value.length) return `本轮共 ${messages.value.length} 条消息`
  return team.value.length ? `${team.value.length} 位 Agent 已就绪` : '随时可以开始提问'
})

/* ------------------------------ 交互 ------------------------------ */
async function selectSession(sessionId) {
  if (streaming.value) {
    ElMessage.warning('当前回答还在进行中，请先停止')
    return
  }
  if (sessionId === currentSessionId.value) return
  await loadMessages(sessionId)
}

function startNewSession() {
  if (!newSession()) return
  input.value = ''
  nextTick(() => textareaRef.value?.focus())
}

async function removeSession(session) {
  try {
    await ElMessageBox.confirm(`确认归档会话「${session.title || '未命名会话'}」？`, '归档会话', {
      type: 'warning',
      confirmButtonText: '归档',
      cancelButtonText: '取消'
    })
  } catch (e) {
    return
  }
  const archived = await archiveSession(session.sessionId)
  if (archived) ElMessage.success('会话已归档')
}

function submit() {
  const text = input.value.trim()
  if (!text || streaming.value) return
  input.value = ''
  send(text)
}

function ask(example) {
  if (streaming.value) return
  send(example)
}

function onKeydown(event) {
  if (event.key !== 'Enter' || event.shiftKey) return
  if (composing.value || event.isComposing || event.keyCode === 229) return
  event.preventDefault()
  if (canSend.value) submit()
}

/** 历史消息「查看执行过程」回放 */
function onReplay(message) {
  loadSteps(message)
}

function goHome() {
  router.push(resolveLandingPath(userStore) || '/')
}

/* ------------------------------ 生命周期 ------------------------------ */
onMounted(async () => {
  loadTeam()
  await loadSessions()

  const preset = typeof route.query.q === 'string' ? route.query.q.trim() : ''
  if (preset) {
    // 消费掉 query，避免刷新页面重复发送
    router.replace({ path: route.path })
    await send(preset)
    return
  }
  nextTick(() => textareaRef.value?.focus())
})
</script>

<style scoped>
.agent-page {
  display: flex;
  height: 100vh;
  overflow: hidden;
  background: #f5f7fa;
}

/* ------------------------------ 左侧会话 ------------------------------ */
.agent-side {
  display: flex;
  flex-direction: column;
  width: 268px;
  flex-shrink: 0;
  background: #0f172a;
  color: #cbd5e1;
}
.side-brand {
  display: flex;
  align-items: center;
  gap: 10px;
  height: 60px;
  padding: 0 16px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.14);
  flex-shrink: 0;
}
.brand-mark {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border-radius: 9px;
  background: linear-gradient(135deg, #2563eb, #1d4ed8);
  color: #fff;
  flex-shrink: 0;
  box-shadow: 0 3px 10px rgba(37, 99, 235, 0.4);
}
.brand-text {
  display: flex;
  flex-direction: column;
  line-height: 1.25;
}
.brand-title {
  font-size: 13.5px;
  font-weight: 600;
  color: #f8fafc;
}
.brand-sub {
  font-size: 10.5px;
  color: #64748b;
  letter-spacing: 1px;
}
.side-actions {
  padding: 12px 12px 6px;
}
.new-btn {
  width: 100%;
  height: 36px;
}
.side-list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 6px 10px 12px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.side-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  padding: 34px 12px;
  color: #64748b;
  font-size: 12.5px;
  text-align: center;
}
.side-empty .el-icon {
  font-size: 22px;
  color: #475569;
}
.side-empty-tip {
  font-size: 11px;
  color: #475569;
}
.side-item {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 9px 10px;
  border: 1px solid transparent;
  border-radius: 9px;
  background: transparent;
  cursor: pointer;
  text-align: left;
  transition: background 0.15s ease, border-color 0.15s ease;
}
.side-item:hover {
  background: rgba(148, 163, 184, 0.1);
}
.side-item.active {
  background: rgba(37, 99, 235, 0.18);
  border-color: rgba(96, 165, 250, 0.4);
}
.side-item-main {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
  flex: 1;
}
.side-item-title {
  font-size: 12.5px;
  color: #e2e8f0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.side-item.active .side-item-title {
  color: #fff;
  font-weight: 500;
}
.side-item-meta {
  font-size: 10.5px;
  color: #64748b;
}
.side-item-del {
  opacity: 0;
  color: #94a3b8;
  font-size: 13px;
  transition: opacity 0.15s ease, color 0.15s ease;
}
.side-item:hover .side-item-del {
  opacity: 1;
}
.side-item-del:hover {
  color: #f87171;
}
.side-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  height: 46px;
  padding: 0 12px;
  border-top: 1px solid rgba(148, 163, 184, 0.14);
  flex-shrink: 0;
}
.back-link {
  color: #94a3b8;
  font-size: 12px;
}
.back-link:hover {
  color: #e2e8f0;
}
.side-user {
  font-size: 11px;
  color: #64748b;
  max-width: 96px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* ------------------------------ 右侧对话 ------------------------------ */
.agent-main {
  position: relative;
  display: flex;
  flex-direction: column;
  flex: 1;
  min-width: 0;
  height: 100vh;
  background: #f7f9fc;
}
.chat-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  height: 60px;
  padding: 0 18px;
  background: #fff;
  border-bottom: 1px solid #e8edf3;
  flex-shrink: 0;
}
.chat-head-left {
  min-width: 0;
}
.chat-title {
  font-size: 14.5px;
  font-weight: 600;
  color: #0f172a;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.chat-sub {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 3px;
  font-size: 11.5px;
  color: #94a3b8;
}
.status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #22c55e;
  box-shadow: 0 0 6px rgba(34, 197, 94, 0.7);
}
.chat-head-right {
  display: flex;
  align-items: center;
  gap: 2px;
  flex-shrink: 0;
}
.head-btn {
  font-size: 12.5px;
  color: #475569;
}

.team-panel-title {
  font-size: 13px;
  font-weight: 600;
  color: #1e293b;
  margin-bottom: 8px;
}
.team-panel-empty {
  font-size: 12px;
  color: #94a3b8;
  padding: 6px 0 10px;
}
.team-row {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 7px 0;
  border-top: 1px solid #f1f5f9;
}
.team-role {
  flex-shrink: 0;
  font-size: 10.5px;
  padding: 2px 6px;
  border-radius: 4px;
  margin-top: 1px;
}
.team-role.manager {
  background: #eff6ff;
  color: #1d4ed8;
}
.team-role.worker {
  background: #f1f5f9;
  color: #64748b;
}
.team-info {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  flex: 1;
}
.team-name {
  font-size: 12.5px;
  color: #1e293b;
  font-weight: 500;
}
.team-desc {
  font-size: 11px;
  color: #94a3b8;
  line-height: 1.5;
}
.team-tools {
  flex-shrink: 0;
  font-size: 10.5px;
  color: #cbd5e1;
}

.chat-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 20px 22px 12px;
  scroll-behavior: smooth;
}
.chat-list {
  max-width: 940px;
  margin: 0 auto;
}

/* ------------------------------ 空状态 ------------------------------ */
.chat-empty {
  max-width: 880px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 22px;
  padding: 18px 0 30px;
}
.empty-hero {
  text-align: center;
}
.empty-logo {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 56px;
  height: 56px;
  border-radius: 16px;
  background: linear-gradient(135deg, #2563eb, #1d4ed8);
  color: #fff;
  box-shadow: 0 8px 22px rgba(37, 99, 235, 0.32);
}
.empty-title {
  margin: 16px 0 0;
  font-size: 20px;
  font-weight: 600;
  color: #0f172a;
}
.empty-desc {
  margin: 10px auto 0;
  max-width: 560px;
  font-size: 13px;
  line-height: 1.8;
  color: #64748b;
}
.team-cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: 10px;
}
.team-card {
  padding: 13px 14px;
  background: #fff;
  border: 1px solid #eef2f7;
  border-radius: 10px;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
}
.team-card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.team-card-name {
  font-size: 13px;
  font-weight: 600;
  color: #1e293b;
}
.team-card-desc {
  margin: 7px 0 0;
  font-size: 11.5px;
  line-height: 1.65;
  color: #94a3b8;
  min-height: 38px;
}
.team-card-tools {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin-top: 8px;
}
.examples {
  background: #fff;
  border: 1px solid #eef2f7;
  border-radius: 10px;
  padding: 14px 16px;
}
.examples-title {
  font-size: 12.5px;
  font-weight: 600;
  color: #475569;
  margin-bottom: 10px;
}
.example-list {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}
.example-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 12px;
  font-size: 12.5px;
  color: #334155;
  background: #f8fafc;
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

/* ------------------------------ 输入区 ------------------------------ */
.chat-input {
  flex-shrink: 0;
  padding: 10px 22px 14px;
  background: linear-gradient(180deg, rgba(247, 249, 252, 0) 0%, #f7f9fc 40%);
}
.input-box {
  max-width: 940px;
  margin: 0 auto;
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  padding: 8px 10px 8px 12px;
  box-shadow: 0 2px 10px rgba(15, 23, 42, 0.05);
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}
.input-box:focus-within {
  border-color: #bfdbfe;
  box-shadow: 0 4px 16px rgba(37, 99, 235, 0.12);
}
.input-area {
  display: block;
  width: 100%;
  min-height: 46px;
  max-height: 160px;
  padding: 4px 2px;
  border: none;
  outline: none;
  resize: vertical;
  font-size: 13.5px;
  line-height: 1.7;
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
.input-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding-top: 4px;
}
.input-hint {
  font-size: 11px;
  color: #cbd5e1;
}
.input-buttons {
  display: flex;
  align-items: center;
  gap: 8px;
}

.to-bottom {
  position: absolute;
  right: 26px;
  bottom: 108px;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  border-radius: 50%;
  border: 1px solid #e2e8f0;
  background: #fff;
  color: #64748b;
  cursor: pointer;
  box-shadow: 0 4px 12px rgba(15, 23, 42, 0.1);
  z-index: 5;
}
.to-bottom:hover {
  color: #2563eb;
  border-color: #bfdbfe;
}
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.15s ease;
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}

@media (max-width: 960px) {
  .agent-side {
    width: 208px;
  }
  .example-list {
    grid-template-columns: minmax(0, 1fr);
  }
}
@media (max-width: 760px) {
  .agent-side {
    display: none;
  }
  .chat-body {
    padding: 14px 12px 8px;
  }
  .chat-input {
    padding: 8px 12px 12px;
  }
}
</style>
