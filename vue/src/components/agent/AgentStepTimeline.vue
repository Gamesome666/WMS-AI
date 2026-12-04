<template>
  <div class="step-timeline" :class="{ 'is-streaming': streaming }">
    <div
      v-for="step in orderedSteps"
      :key="step.stepNo"
      class="exec-step"
      :class="[`type-${step.stepType}`, `status-${statusOf(step)}`]"
    >
      <div class="step-rail">
        <el-icon class="step-icon" :class="{ 'is-loading': statusOf(step) === 'running' }">
          <component :is="iconOf(step)" />
        </el-icon>
      </div>
      <div class="step-body">
        <div class="step-head">
          <span class="step-type">{{ typeText(step) }}</span>
          <span class="step-title">{{ titleOf(step) }}</span>
          <el-tag v-if="step.toolName" size="small" type="info" effect="plain">
            {{ step.toolName }}
          </el-tag>
          <span v-if="step.durationMs > 0" class="step-duration">
            {{ formatDuration(step.durationMs) }}
          </span>
        </div>
        <div v-if="step.summary" class="step-summary">{{ truncate(step.summary, 120) }}</div>
        <div v-else-if="statusOf(step) === 'running'" class="step-summary muted">
          <template v-if="step.input && step.stepType === 'tool_start'">
            {{ truncate(inputText(step.input), 120) }}
          </template>
          <template v-else>正在执行…</template>
        </div>
      </div>
    </div>

    <!-- 流式但暂无 running 步骤时，补一条占位，避免界面像卡住了 -->
    <div v-if="showPending" class="exec-step exec-step-pending status-running">
      <div class="step-rail">
        <el-icon class="step-icon is-loading"><Loading /></el-icon>
      </div>
      <div class="step-body">
        <div class="step-head">
          <span class="step-title">正在执行…</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { formatDuration, stepStatus, stepTypeText, truncate } from '@/composables/useAgentChat'

const props = defineProps({
  steps: { type: Array, default: () => [] },
  streaming: { type: Boolean, default: false }
})

/** 按 stepNo 排序：后端同一 stepNo 会先 running 再 success */
const orderedSteps = computed(() =>
  (Array.isArray(props.steps) ? props.steps.slice() : []).sort(
    (a, b) => (a.stepNo || 0) - (b.stepNo || 0)
  )
)

function statusOf(step) {
  return stepStatus(step, orderedSteps.value)
}

const showPending = computed(() => {
  if (!props.streaming) return false
  return !orderedSteps.value.some((step) => statusOf(step) === 'running')
})

function typeText(step) {
  return stepTypeText(step)
}

/** step.input 可能是对象，统一转成可读文本 */
function inputText(input) {
  if (!input) return ''
  if (typeof input === 'string') return input
  try {
    return JSON.stringify(input)
  } catch (e) {
    return String(input)
  }
}

function titleOf(step) {
  if (step.title) return step.title
  if (step.stepType === 'delegate') {
    if (step.agentName && step.agentLabel) return `${step.agentName} → ${step.agentLabel}`
    if (step.agentLabel) return `分派给 ${step.agentLabel}`
    return '分派专家'
  }
  if (step.toolName) return step.toolName
  if (step.agentLabel) return step.agentLabel
  if (step.agentName) return step.agentName
  return '执行中'
}

function iconOf(step) {
  const status = statusOf(step)
  if (status === 'running') return 'Loading'
  if (status === 'error') return 'CircleClose'
  if (step.stepType === 'delegate') return 'Share'
  if (step.stepType === 'tool_end') return 'CircleCheck'
  if (step.stepType === 'tool_start') return 'Tools'
  if (step.stepType === 'plan') return 'Compass'
  if (step.stepType === 'summary') return 'Document'
  if (step.stepType === 'answer') return 'ChatDotRound'
  return 'CircleCheck'
}
</script>

<style scoped>
.step-timeline {
  padding: 10px 12px 2px;
  border-top: 1px solid #f1f5f9;
}

.exec-step {
  display: flex;
  gap: 10px;
  padding-bottom: 10px;
  position: relative;
}
.exec-step:not(:last-child)::before {
  content: '';
  position: absolute;
  left: 9px;
  top: 20px;
  bottom: 0;
  width: 1px;
  background: #eef2f7;
}
.step-rail {
  flex-shrink: 0;
  width: 19px;
  display: flex;
  justify-content: center;
  padding-top: 1px;
}
.step-icon {
  font-size: 13px;
  color: #94a3b8;
  background: #fff;
}
.exec-step.status-running .step-icon {
  color: #2563eb;
}
.exec-step.status-success .step-icon {
  color: #10b981;
}
.exec-step.status-error .step-icon {
  color: #dc2626;
}
.exec-step.type-delegate .step-icon {
  color: #8b5cf6;
}
.step-body {
  min-width: 0;
  flex: 1;
}
.step-head {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  line-height: 1.6;
}
.step-type {
  font-size: 10.5px;
  color: #64748b;
  background: #f1f5f9;
  border-radius: 4px;
  padding: 1px 5px;
  flex-shrink: 0;
}
.step-title {
  font-size: 12.5px;
  color: #1e293b;
  font-weight: 500;
}
.step-duration {
  font-size: 11px;
  color: #94a3b8;
  font-variant-numeric: tabular-nums;
}
.step-summary {
  margin-top: 3px;
  font-size: 11.5px;
  line-height: 1.65;
  color: #64748b;
  word-break: break-word;
}
.step-summary.muted {
  color: #94a3b8;
}
.exec-step.status-running .step-title::after {
  content: '…';
  color: #94a3b8;
}
.exec-step-pending .step-title {
  color: #94a3b8;
  font-weight: 400;
}
</style>
