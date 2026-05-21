<template>
  <div ref="container" class="chart-root"></div>
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'

const props = defineProps({
  valence: { type: Number, required: true },
  arousal: { type: Number, required: true }
})

const container = ref(null)

let chart
let handleResize

const clamp01 = (v) => Math.max(0, Math.min(1, Number(v) || 0))

const valenceToPointStyle = (valence) => {
  const v = clamp01(valence)
  if (v >= 0.5) {
    const t = (v - 0.5) / 0.5
    const a = 0.45 + t * 0.25
    return {
      color: '#f97316',
      shadowColor: `rgba(249, 115, 22, ${a.toFixed(3)})`
    }
  }
  const t = v / 0.5
  const a = 0.45 + (1 - t) * 0.25
  return {
    color: '#3b82f6',
    shadowColor: `rgba(59, 130, 246, ${a.toFixed(3)})`
  }
}

const buildOption = (valence, arousal) => {
  const v = clamp01(valence)
  const a = clamp01(arousal)
  const pointStyle = valenceToPointStyle(v)

  return {
    animation: true,
    animationDuration: 400,
    animationDurationUpdate: 450,
    animationEasing: 'cubicOut',
    animationEasingUpdate: 'cubicOut',
    grid: { left: 56, right: 24, top: 28, bottom: 48 },
    xAxis: {
      type: 'value',
      name: 'Valence',
      min: 0,
      max: 1,
      splitNumber: 5,
      axisLine: { lineStyle: { color: 'rgba(148, 163, 184, 0.8)' } },
      axisLabel: { color: 'rgba(71, 85, 105, 0.9)' },
      splitLine: { lineStyle: { color: 'rgba(148, 163, 184, 0.18)' } }
    },
    yAxis: {
      type: 'value',
      name: 'Arousal',
      min: 0,
      max: 1,
      splitNumber: 5,
      axisLine: { lineStyle: { color: 'rgba(148, 163, 184, 0.8)' } },
      axisLabel: { color: 'rgba(71, 85, 105, 0.9)' },
      splitLine: { lineStyle: { color: 'rgba(148, 163, 184, 0.18)' } }
    },
    tooltip: {
      trigger: 'item',
      formatter: (p) => {
        const vv = (p?.value?.[0] ?? 0).toFixed(3)
        const aa = (p?.value?.[1] ?? 0).toFixed(3)
        return `Valence: ${vv}<br/>Arousal: ${aa}`
      }
    },
    series: [
      {
        type: 'scatter',
        symbol: 'circle',
        symbolSize: 18,
        data: [[v, a]],
        itemStyle: {
          color: pointStyle.color,
          shadowBlur: 22,
          shadowColor: pointStyle.shadowColor,
          shadowOffsetX: 0,
          shadowOffsetY: 0
        },
        markLine: {
          silent: true,
          symbol: 'none',
          lineStyle: { color: 'rgba(15, 23, 42, 0.25)', width: 1.5, type: 'solid' },
          data: [{ xAxis: 0.5 }, { yAxis: 0.5 }]
        },
        markArea: {
          silent: true,
          itemStyle: { opacity: 1 },
          label: {
            show: true,
            color: 'rgba(15, 23, 42, 0.55)',
            fontWeight: 700,
            fontSize: 12,
            lineHeight: 16,
            overflow: 'break',
            width: 140
          },
          data: [
            [
              {
                name: '兴奋/欢快 (高V, 高A)',
                xAxis: 0.5,
                yAxis: 0.5,
                itemStyle: { color: 'rgba(239, 68, 68, 0.06)' }
              },
              { xAxis: 1, yAxis: 1 }
            ],
            [
              {
                name: '紧张/愤怒 (低V, 高A)',
                xAxis: 0,
                yAxis: 0.5,
                itemStyle: { color: 'rgba(245, 158, 11, 0.06)' }
              },
              { xAxis: 0.5, yAxis: 1 }
            ],
            [
              {
                name: '悲伤/抑郁 (低V, 低A)',
                xAxis: 0,
                yAxis: 0,
                itemStyle: { color: 'rgba(37, 99, 235, 0.06)' }
              },
              { xAxis: 0.5, yAxis: 0.5 }
            ],
            [
              {
                name: '平静/放松 (高V, 低A)',
                xAxis: 0.5,
                yAxis: 0,
                itemStyle: { color: 'rgba(20, 184, 166, 0.06)' }
              },
              { xAxis: 1, yAxis: 0.5 }
            ]
          ]
        }
      }
    ]
  }
}

const updatePoint = (valence, arousal) => {
  if (!chart) return
  const v = clamp01(valence)
  const a = clamp01(arousal)
  const pointStyle = valenceToPointStyle(v)
  chart.setOption(
    {
      series: [
        {
          data: [[v, a]],
          itemStyle: {
            color: pointStyle.color,
            shadowColor: pointStyle.shadowColor
          }
        }
      ]
    },
    { notMerge: false, lazyUpdate: true }
  )
}

onMounted(() => {
  if (!container.value) return
  chart = echarts.init(container.value)
  chart.setOption(buildOption(props.valence, props.arousal), true)

  handleResize = () => {
    if (chart) chart.resize()
  }
  window.addEventListener('resize', handleResize)
})

watch(
  () => [props.valence, props.arousal],
  ([v, a]) => {
    updatePoint(v, a)
  }
)

onBeforeUnmount(() => {
  if (handleResize) window.removeEventListener('resize', handleResize)
  if (chart) chart.dispose()
  chart = undefined
  handleResize = undefined
})
</script>

<style scoped>
.chart-root {
  width: 100%;
  height: 400px;
}
</style>
