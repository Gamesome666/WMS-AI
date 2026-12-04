<template>
  <div class="agent-msg" :class="[message.role, { 'is-compact': compact }]">
    <!-- 用户提问：右对齐气泡 -->
    <template v-if="isUser">
      <div class="bubble user-bubble">{{ message.content }}</div>
      <el-avatar v-if="!compact" :size="30" class="msg-avatar user-avatar">{{ avatarText }}</el-avatar>
    </template>

    <!-- AI 回答：折叠统计条 + 执行时间线 + Markdown + 引用跳转 -->
    <template v-else>
      <el-avatar v-if="!compact" :size="30" class="msg-avatar agent-avatar">
        <el-icon :size="16"><Cpu /></el-icon>
      </el-avatar>

      <div class="msg-main">
        <div v-if="showBar" class="exec" :class="{ 'is-streaming': isStreaming }">
          <button type="button" class="exec-bar" @click="onBarClick">
            <el-icon class="exec-caret">
              <component :is="barCaret" />
            </el-icon>
            <span class="exec-text">{{ barText }}</span>
            <span v-if="props.message.stepsLoading" class="exec-action muted">加载中…</span>
            <span v-else-if="isStreaming" class="exec-action">
              <span class="live-dot" />执行中
            </span>
            <span v-else-if="hasSteps" class="exec-action">{{ expanded ? '收起' : '展开执行过程' }}</span>
            <span v-else-if="canReplay" class="exec-action">查看执行过程</span>
          </button>

          <AgentStepTimeline
            v-if="hasSteps && expanded"
            :steps="message.steps"
            :streaming="isStreaming"
          />
        </div>

        <div class="bubble agent-bubble">
          <div v-if="message.error" class="error-block">
            <el-icon><WarningFilled /></el-icon>
            <span>{{ message.error }}</span>
          </div>
          <div v-else class="markdown-body" v-html="html" />
          <span v-if="isStreaming" class="typing-caret" />
          <div v-if="message.stopped" class="stopped-block">
            <el-icon><VideoPause /></el-icon>
            <span>已停止生成，以上为已输出内容</span>
          </div>
        </div>

        <ReferenceChips
          v-if="references.length"
          :items="references"
          @navigate="(item) => emit('navigate', item)"
        />
      </div>
    </template>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import MarkdownIt from 'markdown-it'
import { useUserStore } from '@/stores/user'
import { countAgents, countTools, summaryText } from '@/composables/useAgentChat'
import AgentStepTimeline from './AgentStepTimeline.vue'
import ReferenceChips from './ReferenceChips.vue'

const props = defineProps({
  /** 单条消息：{ role, content, steps, references, agentsUsed, toolCalls, durationMs, ... } */
  message: { type: Object, required: true },
  /** 是否正在流式输出（缺省读 message.streaming） */
  streaming: { type: Boolean, default: false },
  /** 浮窗等窄容器下使用紧凑排版（不显示头像、缩小间距） */
  compact: { type: Boolean, default: false }
})

const emit = defineEmits(['replay', 'navigate'])

const userStore = useUserStore()

/* ------------------------------ Markdown ------------------------------ */
const md = new MarkdownIt({ html: false, linkify: true, breaks: true })
const defaultLinkOpen =
  md.renderer.rules.link_open ||
  ((tokens, idx, options, env, self) => self.renderToken(tokens, idx, options))
md.renderer.rules.link_open = (tokens, idx, options, env, self) => {
  tokens[idx].attrSet('target', '_blank')
  tokens[idx].attrSet('rel', 'noopener noreferrer')
  return defaultLinkOpen(tokens, idx, options, env, self)
}

const html = computed(() => {
  const text = props.message?.content
  if (!text) return ''
  try {
    return md.render(String(text))
  } catch (e) {
    return String(text)
  }
})

/* ------------------------------ 派生状态 ------------------------------ */
const isUser = computed(() => props.message?.role === 'user')
const isStreaming = computed(() => Boolean(props.streaming || props.message?.streaming))
const hasSteps = computed(() => Array.isArray(props.message?.steps) && props.message.steps.length > 0)
const expanded = computed(() => Boolean(props.message?.expanded))
const references = computed(() => (Array.isArray(props.message?.references) ? props.message.references : []))
const canReplay = computed(
  () => Boolean(props.message?.historical) && !hasSteps.value && !isStreaming.value
)
const showBar = computed(
  () => isStreaming.value || hasSteps.value || canReplay.value || Boolean(props.message?.stepsLoading)
)
const avatarText = computed(() => userStore.avatarText || 'U')

const barCaret = computed(() => (expanded.value && hasSteps.value ? 'ArrowDown' : 'ArrowRight'))

/** 折叠统计条文案：执行中显示实时协同情况，结束后显示 `已协同 N 位专家 · M 次工具调用 · 3.2s` */
const barText = computed(() => {
  const steps = Array.isArray(props.message?.steps) ? props.message.steps : []
  if (isStreaming.value) {
    const agents = countAgents(steps)
    const tools = countTools(steps)
    const parts = []
    if (agents) parts.push(`${agents} 位专家`)
    if (tools) parts.push(`${tools} 次工具调用`)
    return parts.length ? `执行中 · 已协同 ${parts.join(' · ')}` : '正在理解问题…'
  }
  return summaryText(props.message)
})

function toggle() {
  if (!props.message) return
  props.message.expanded = !props.message.expanded
}

function onBarClick() {
  if (props.message?.stepsLoading) return
  if (hasSteps.value) {
    toggle()
    return
  }
  if (canReplay.value) emit('replay', props.message)
}
</script>

<style scoped>
.agent-msg {
  display: flex;
  gap: 10px;
  margin: 0 auto 18px;
}
.agent-msg.user {
  justify-content: flex-end;
  align-items: flex-start;
}
.agent-msg.assistant {
  align-items: flex-start;
}
.msg-avatar {
  flex-shrink: 0;
}
.user-avatar {
  background: linear-gradient(135deg, #475569, #334155);
  color: #fff;
  font-size: 12px;
  font-weight: 600;
}
.agent-avatar {
  background: linear-gradient(135deg, #2563eb, #1d4ed8);
  color: #fff;
}
.msg-main {
  min-width: 0;
  max-width: calc(100% - 44px);
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.bubble {
  border-radius: 12px;
  font-size: 13.5px;
  line-height: 1.75;
  word-break: break-word;
}
.user-bubble {
  max-width: 640px;
  padding: 10px 14px;
  background: linear-gradient(135deg, #2563eb, #1d4ed8);
  color: #fff;
  border-top-right-radius: 4px;
  white-space: pre-wrap;
}
.agent-bubble {
  padding: 12px 16px;
  background: #fff;
  color: #1e293b;
  border: 1px solid #eef2f7;
  border-top-left-radius: 4px;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
}
.agent-bubble :deep(.markdown-body) {
  font-size: 13.5px;
}
.agent-bubble :deep(.markdown-body p:first-child) {
  margin-top: 0;
}
.agent-bubble :deep(.markdown-body p:last-child) {
  margin-bottom: 0;
}
.agent-bubble :deep(.markdown-body table) {
  display: block;
  overflow-x: auto;
  max-width: 100%;
}
.typing-caret {
  display: inline-block;
  width: 7px;
  height: 15px;
  margin-left: 2px;
  vertical-align: -2px;
  background: #2563eb;
  border-radius: 1px;
  animation: caret-blink 1s steps(2, start) infinite;
}
@keyframes caret-blink {
  0%,
  50% {
    opacity: 1;
  }
  50.01%,
  100% {
    opacity: 0;
  }
}
.error-block {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  color: #dc2626;
  font-size: 13px;
  line-height: 1.7;
}
.error-block .el-icon {
  margin-top: 3px;
  flex-shrink: 0;
}
.stopped-block {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 8px;
  font-size: 11.5px;
  color: #94a3b8;
}

/* 折叠统计条 */
.exec {
  background: #fff;
  border: 1px solid #eef2f7;
  border-radius: 10px;
  overflow: hidden;
}
.exec.is-streaming {
  border-color: #dbeafe;
}
.exec-bar {
  display: flex;
  align-items: center;
  gap: 7px;
  width: 100%;
  padding: 8px 12px;
  background: #f8fafc;
  border: none;
  cursor: pointer;
  font-size: 12px;
  color: #475569;
  text-align: left;
  transition: background 0.15s ease;
}
.exec-bar:hover {
  background: #f1f5f9;
}
.exec-caret {
  font-size: 12px;
  color: #64748b;
}
.exec-text {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-weight: 500;
  color: #334155;
}
.exec-action {
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  color: #2563eb;
}
.exec-action.muted {
  color: #94a3b8;
}
.live-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #2563eb;
  animation: live-pulse 1.1s ease-in-out infinite;
}
@keyframes live-pulse {
  0%,
  100% {
    opacity: 0.35;
    transform: scale(0.85);
  }
  50% {
    opacity: 1;
    transform: scale(1.1);
  }
}

/* 浮窗紧凑排版 */
.agent-msg.is-compact {
  gap: 0;
  margin-bottom: 12px;
}
.agent-msg.is-compact .msg-main {
  max-width: 100%;
  gap: 6px;
}
.agent-msg.is-compact .bubble {
  font-size: 13px;
  line-height: 1.7;
}
.agent-msg.is-compact .agent-bubble {
  padding: 9px 12px;
}
.agent-msg.is-compact .user-bubble {
  max-width: 100%;
  padding: 8px 12px;
}
.agent-msg.is-compact .exec-bar {
  padding: 6px 10px;
  font-size: 11.5px;
}
.agent-msg.is-compact .exec :deep(.step-timeline) {
  padding: 8px 10px 0;
}
.agent-msg.is-compact :deep(.ref-chip) {
  font-size: 11.5px;
  padding: 3px 7px;
}
.agent-msg.is-compact :deep(.chip-text) {
  max-width: 150px;
}
</style>
