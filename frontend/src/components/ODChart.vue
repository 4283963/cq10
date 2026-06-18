<template>
  <div class="chart-wrap">
    <div class="panel-header">
      <h3>OD 矩阵分析</h3>
      <div class="panel-tabs">
        <button
          class="tab-btn"
          :class="{ active: chartType === 'topRoutes' }"
          @click="chartType = 'topRoutes'; renderChart()"
        >
          热门线路
        </button>
        <button
          class="tab-btn"
          :class="{ active: chartType === 'stationFlow' }"
          @click="chartType = 'stationFlow'; renderChart()"
        >
          站点客流
        </button>
        <button
          class="tab-btn"
          :class="{ active: chartType === 'matrix' }"
          @click="chartType = 'matrix'; renderChart()"
        >
          OD矩阵
        </button>
      </div>
    </div>
    <div ref="chartEl" class="chart-container"></div>
  </div>
</template>

<script setup>
import { ref, onMounted, watch, nextTick, onBeforeUnmount } from 'vue'
import * as echarts from 'echarts'

const props = defineProps({
  odData: {
    type: Object,
    default: () => null,
  },
})

const chartEl = ref(null)
let chart = null
const chartType = ref('topRoutes')

function initChart() {
  if (!chartEl.value) return
  chart = echarts.init(chartEl.value)
  renderChart()

  const handleResize = () => chart && chart.resize()
  window.addEventListener('resize', handleResize)
  return handleResize
}

let resizeHandler = null

function getColor(idx) {
  const palette = [
    '#1890ff',
    '#52c41a',
    '#fa8c16',
    '#f5222d',
    '#722ed1',
    '#13c2c2',
    '#eb2f96',
    '#faad14',
    '#2f54eb',
    '#a0d911',
  ]
  return palette[idx % palette.length]
}

function renderTopRoutes() {
  if (!props.odData?.top_od_routes?.length) {
    chart.setOption({
      title: {
        text: '暂无数据',
        left: 'center',
        top: 'center',
        textStyle: { color: '#bfbfbf', fontSize: 14, fontWeight: 400 },
      },
    })
    return
  }

  const routes = [...props.odData.top_od_routes].reverse()

  chart.setOption({
    title: { text: '', show: false },
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      formatter: (params) => {
        const p = params[0]
        const route = routes[p.dataIndex]
        return `<div style="padding:4px 8px">
          <div style="font-weight:600;margin-bottom:4px">${route.from} → ${route.to}</div>
          <div>客流量：<b>${route.count}</b> 人次</div>
        </div>`
      },
    },
    grid: {
      left: 100,
      right: 30,
      top: 20,
      bottom: 30,
      containLabel: false,
    },
    xAxis: {
      type: 'value',
      name: '人次',
      nameTextStyle: { fontSize: 11, color: '#8c8c8c' },
      axisLine: { lineStyle: { color: '#e8e8e8' } },
      splitLine: { lineStyle: { color: '#f5f5f5' } },
    },
    yAxis: {
      type: 'category',
      data: routes.map((r) => `${r.from.slice(0, 4)}→${r.to.slice(0, 4)}`),
      axisLine: { lineStyle: { color: '#e8e8e8' } },
      axisLabel: { fontSize: 11, color: '#595959' },
      axisTick: { show: false },
    },
    series: [
      {
        type: 'bar',
        data: routes.map((r, i) => ({
          value: r.count,
          itemStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 1, 0, [
              { offset: 0, color: '#91caff' },
              { offset: 1, color: getColor(i) },
            ]),
            borderRadius: [0, 4, 4, 0],
          },
        })),
        barWidth: 14,
        label: {
          show: true,
          position: 'right',
          fontSize: 11,
          color: '#595959',
          formatter: '{c}',
        },
      },
    ],
  })
}

function renderStationFlow() {
  if (!props.odData?.board_totals || !props.odData?.alight_totals) {
    chart.setOption({
      title: {
        text: '暂无数据',
        left: 'center',
        top: 'center',
        textStyle: { color: '#bfbfbf', fontSize: 14, fontWeight: 400 },
      },
    })
    return
  }

  const stations = props.odData.stations || []
  const data = stations
    .map((s) => ({
      station: s,
      board: props.odData.board_totals[s] || 0,
      alight: props.odData.alight_totals[s] || 0,
      total: (props.odData.board_totals[s] || 0) + (props.odData.alight_totals[s] || 0),
    }))
    .sort((a, b) => b.total - a.total)
    .slice(0, 12)

  const labels = data.map((d) => d.station.replace('站', ''))

  chart.setOption({
    title: { text: '', show: false },
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
    },
    legend: {
      data: ['上车客流', '下车客流'],
      top: 4,
      right: 10,
      itemWidth: 12,
      itemHeight: 10,
      textStyle: { fontSize: 11, color: '#595959' },
    },
    grid: {
      left: 50,
      right: 20,
      top: 40,
      bottom: 55,
      containLabel: false,
    },
    xAxis: {
      type: 'category',
      data: labels,
      axisLine: { lineStyle: { color: '#e8e8e8' } },
      axisLabel: {
        fontSize: 10,
        color: '#595959',
        rotate: 35,
        interval: 0,
      },
      axisTick: { show: false },
    },
    yAxis: {
      type: 'value',
      name: '人次',
      nameTextStyle: { fontSize: 11, color: '#8c8c8c' },
      axisLine: { lineStyle: { color: '#e8e8e8' } },
      splitLine: { lineStyle: { color: '#f5f5f5' } },
    },
    series: [
      {
        name: '上车客流',
        type: 'bar',
        stack: 'total',
        data: data.map((d) => d.board),
        itemStyle: {
          color: '#1890ff',
          borderRadius: [0, 0, 0, 0],
        },
        barWidth: 18,
      },
      {
        name: '下车客流',
        type: 'bar',
        stack: 'total',
        data: data.map((d) => d.alight),
        itemStyle: {
          color: '#52c41a',
          borderRadius: [4, 4, 0, 0],
        },
        barWidth: 18,
      },
    ],
  })
}

function renderMatrix() {
  if (!props.odData?.stations || !props.odData?.od_matrix) {
    chart.setOption({
      title: {
        text: '暂无数据',
        left: 'center',
        top: 'center',
        textStyle: { color: '#bfbfbf', fontSize: 14, fontWeight: 400 },
      },
    })
    return
  }

  const stations = props.odData.stations
  const matrixData = props.odData.od_matrix

  const dataMap = {}
  matrixData.forEach((item) => {
    dataMap[`${item.from}-${item.to}`] = item.count
  })

  const displayStations = stations.length > 12 ? stations.slice(0, 12) : stations
  const shortLabels = displayStations.map((s) => s.replace('站', ''))

  let maxVal = 0
  const heatData = []
  for (let i = 0; i < displayStations.length; i++) {
    for (let j = 0; j < displayStations.length; j++) {
      const val = dataMap[`${displayStations[i]}-${displayStations[j]}`] || 0
      heatData.push([j, i, val])
      if (val > maxVal) maxVal = val
    }
  }

  chart.setOption({
    title: { text: '', show: false },
    tooltip: {
      position: 'top',
      formatter: (p) => {
        const from = displayStations[p.data[1]]
        const to = displayStations[p.data[0]]
        return `<div style="padding:4px 8px">
          <div style="font-weight:600;margin-bottom:4px">${from} → ${to}</div>
          <div>客流：<b>${p.data[2]}</b> 人次</div>
        </div>`
      },
    },
    grid: {
      left: 80,
      right: 30,
      top: 30,
      bottom: 60,
      containLabel: false,
    },
    xAxis: {
      type: 'category',
      data: shortLabels,
      splitArea: { show: true, areaStyle: { color: ['#fff', '#fafafa'] } },
      axisLabel: {
        fontSize: 10,
        color: '#595959',
        rotate: 35,
        interval: 0,
      },
      axisLine: { lineStyle: { color: '#e8e8e8' } },
    },
    yAxis: {
      type: 'category',
      data: shortLabels,
      splitArea: { show: true },
      axisLabel: { fontSize: 10, color: '#595959' },
      axisLine: { lineStyle: { color: '#e8e8e8' } },
    },
    visualMap: {
      min: 0,
      max: maxVal || 1,
      calculable: false,
      orient: 'horizontal',
      left: 'center',
      bottom: 5,
      itemWidth: 12,
      itemHeight: 120,
      textStyle: { fontSize: 10, color: '#8c8c8c' },
      inRange: {
        color: ['#f5f9ff', '#bae7ff', '#40a9ff', '#096dd9', '#003a8c'],
      },
    },
    series: [
      {
        name: 'OD客流',
        type: 'heatmap',
        data: heatData,
        label: {
          show: maxVal > 0,
          fontSize: 9,
          color: '#595959',
          formatter: (p) => (p.data[2] > 0 ? p.data[2] : ''),
        },
        emphasis: {
          itemStyle: {
            shadowBlur: 8,
            shadowColor: 'rgba(0,0,0,0.3)',
            borderColor: '#1890ff',
            borderWidth: 1.5,
          },
        },
      },
    ],
  })
}

function renderChart() {
  if (!chart || !props.odData) return

  if (chartType.value === 'topRoutes') {
    renderTopRoutes()
  } else if (chartType.value === 'stationFlow') {
    renderStationFlow()
  } else if (chartType.value === 'matrix') {
    renderMatrix()
  }
}

watch(
  () => props.odData,
  async () => {
    await nextTick()
    if (!chart && chartEl.value) {
      resizeHandler = initChart()
    } else {
      renderChart()
    }
  },
  { deep: true }
)

onMounted(async () => {
  await nextTick()
  if (chartEl.value && !chart) {
    resizeHandler = initChart()
  }
})

onBeforeUnmount(() => {
  if (resizeHandler) {
    window.removeEventListener('resize', resizeHandler)
  }
  if (chart) {
    chart.dispose()
    chart = null
  }
})

defineExpose({ renderChart })
</script>

<style scoped>
.chart-wrap {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
</style>
