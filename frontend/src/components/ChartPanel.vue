<script setup>
import { ref, watch, onMounted, onBeforeUnmount } from 'vue'
import * as echarts from 'echarts/core'
import { PieChart, BarChart, LineChart } from 'echarts/charts'
import { TooltipComponent, LegendComponent, GridComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
echarts.use([PieChart, BarChart, LineChart, TooltipComponent, LegendComponent, GridComponent, CanvasRenderer])
const props = defineProps({ option: { type: Object, required: true }, label: String })
const host = ref()
let chart, observer
const resize = () => chart?.resize()
onMounted(() => {
  chart = echarts.init(host.value)
  chart.setOption(props.option)
  observer = new ResizeObserver(resize)
  observer.observe(host.value)
  window.addEventListener('resize', resize)
})
watch(() => props.option, option => chart?.setOption(option, true), { deep: true })
onBeforeUnmount(() => {
  observer?.disconnect()
  window.removeEventListener('resize', resize)
  chart?.dispose()
})
</script>
<template><div ref="host" class="chart" role="img" :aria-label="label || '数据统计图表'"></div></template>