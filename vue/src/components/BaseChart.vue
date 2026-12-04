<template>
  <div ref="containerRef" class="base-chart" :style="{ height: `${height}px` }" />
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts/core'
import { BarChart, LineChart, PieChart } from 'echarts/charts'
import {
  GridComponent,
  LegendComponent,
  TitleComponent,
  TooltipComponent
} from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'

// 按需注册，避免整个 echarts 打进看板包体
echarts.use([
  BarChart,
  LineChart,
  PieChart,
  GridComponent,
  TooltipComponent,
  LegendComponent,
  TitleComponent,
  CanvasRenderer
])

defineOptions({ name: 'BaseChart' })

const props = defineProps({
  option: { type: Object, default: () => ({}) },
  height: { type: Number, default: 300 },
  /** 数据为空时仍然渲染骨架（由父组件决定是否展示空态） */
  autoResize: { type: Boolean, default: true }
})

const containerRef = ref(null)
let chart = null
let observer = null

function render() {
  if (!containerRef.value) return
  if (!chart) chart = echarts.init(containerRef.value)
  const option = props.option || {}
  // notMerge=true：切换天数 / 数据整体替换时避免残留旧系列
  chart.setOption(option, true)
  chart.resize()
}

function resize() {
  if (chart) chart.resize()
}

onMounted(() => {
  render()
  if (props.autoResize) {
    window.addEventListener('resize', resize)
    if (typeof ResizeObserver !== 'undefined') {
      observer = new ResizeObserver(() => resize())
      if (containerRef.value) observer.observe(containerRef.value)
    }
  }
})

watch(
  () => props.option,
  () => render(),
  { deep: true }
)

onBeforeUnmount(() => {
  window.removeEventListener('resize', resize)
  if (observer) {
    observer.disconnect()
    observer = null
  }
  if (chart) {
    chart.dispose()
    chart = null
  }
})

defineExpose({ resize })
</script>

<style scoped>
.base-chart {
  width: 100%;
}
</style>
