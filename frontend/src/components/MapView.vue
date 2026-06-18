<template>
  <div class="map-wrap">
    <div class="panel-header">
      <h3>客流热力分布地图</h3>
      <div class="panel-tabs">
        <button
          class="tab-btn"
          :class="{ active: viewMode === 'heatmap' }"
          @click="viewMode = 'heatmap'; renderMap()"
        >
          热力图
        </button>
        <button
          class="tab-btn"
          :class="{ active: viewMode === 'stations' }"
          @click="viewMode = 'stations'; renderMap()"
        >
          站点
        </button>
        <button
          class="tab-btn"
          :class="{ active: viewMode === 'odlines' }"
          @click="viewMode = 'odlines'; renderMap()"
        >
          OD线路
        </button>
      </div>
    </div>
    <div class="map-container">
      <div ref="mapEl" class="map-canvas"></div>

      <div v-if="heatmapData" class="time-control-overlay">
        <div class="time-control-card">
          <div class="time-control-header">
            <span class="time-title">⏱ 时段筛选</span>
            <span class="time-range-label">
              {{ formatHour(startHour) }} - {{ formatHour(endHour) }}
            </span>
          </div>

          <div class="preset-buttons">
            <button
              v-for="preset in presets"
              :key="preset.label"
              class="preset-btn"
              :class="{ active: isPresetActive(preset) }"
              @click="applyPreset(preset)"
            >
              {{ preset.label }}
            </button>
          </div>

          <div class="dual-slider">
            <div class="slider-track"></div>
            <div
              class="slider-range"
              :style="rangeStyle"
            ></div>
            <input
              type="range"
              min="0"
              max="23"
              step="1"
              :value="startHour"
              class="slider slider-min"
              @input="onStartInput"
            />
            <input
              type="range"
              min="0"
              max="23"
              step="1"
              :value="endHour"
              class="slider slider-max"
              @input="onEndInput"
            />
          </div>

          <div class="hour-ticks">
            <span v-for="h in [0, 4, 8, 12, 16, 20, 23]" :key="h">{{ h }}</span>
          </div>

          <div class="time-footer">
            <span class="filtered-trips">
              <span v-if="loadingTime" class="loading-dot"></span>
              当前时段客流：{{ heatmapData.filtered_trips ?? '-' }} 人次
            </span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, watch, nextTick, onBeforeUnmount, computed } from 'vue'
import L from 'leaflet'
import 'leaflet.heat'

const props = defineProps({
  heatmapData: {
    type: Object,
    default: () => null,
  },
  loadingTime: {
    type: Boolean,
    default: false,
  },
})

const emit = defineEmits(['time-range-change'])

const mapEl = ref(null)
let map = null
let heatLayer = null
let stationLayer = null
let odLineLayer = null
const viewMode = ref('heatmap')

const MIN_HOUR = 0
const MAX_HOUR = 23
const startHour = ref(7)
const endHour = ref(9)

const presets = [
  { label: '全天', start: 0, end: 23 },
  { label: '早高峰', start: 7, end: 9 },
  { label: '平峰', start: 10, end: 16 },
  { label: '晚高峰', start: 17, end: 19 },
]

const rangeStyle = computed(() => {
  const total = MAX_HOUR - MIN_HOUR
  const leftPct = ((startHour.value - MIN_HOUR) / total) * 100
  const rightPct = ((endHour.value - MIN_HOUR) / total) * 100
  return {
    left: leftPct + '%',
    width: (rightPct - leftPct) + '%',
  }
})

function formatHour(h) {
  return String(h).padStart(2, '0') + ':00'
}

function isPresetActive(preset) {
  return startHour.value === preset.start && endHour.value === preset.end
}

function applyPreset(preset) {
  startHour.value = preset.start
  endHour.value = preset.end
  emitChange()
}

function onStartInput(e) {
  let val = parseInt(e.target.value)
  if (val >= endHour.value) {
    val = endHour.value
    e.target.value = val
  }
  startHour.value = val
  emitChange()
}

function onEndInput(e) {
  let val = parseInt(e.target.value)
  if (val <= startHour.value) {
    val = startHour.value
    e.target.value = val
  }
  endHour.value = val
  emitChange()
}

let emitTimer = null
function emitChange() {
  if (emitTimer) clearTimeout(emitTimer)
  emitTimer = setTimeout(() => {
    emit('time-range-change', {
      start_hour: startHour.value,
      end_hour: endHour.value,
    })
    emitTimer = null
  }, 300)
}

function initMap() {
  if (!mapEl.value) return

  const center = props.heatmapData?.center || [39.9087, 116.4074]

  map = L.map(mapEl.value).setView(center, 13)

  L.tileLayer(
    'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',
    {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 18,
    }
  ).addTo(map)

  renderMap()
}

function clearLayers() {
  if (heatLayer) {
    map.removeLayer(heatLayer)
    heatLayer = null
  }
  if (stationLayer) {
    map.removeLayer(stationLayer)
    stationLayer = null
  }
  if (odLineLayer) {
    map.removeLayer(odLineLayer)
    odLineLayer = null
  }
}

function renderHeatmap() {
  if (!props.heatmapData?.heat_points?.length) return

  const maxVal = Math.max(...props.heatmapData.heat_points.map((p) => p[2]), 1)

  const points = props.heatmapData.heat_points.map((p) => [
    p[0],
    p[1],
    Math.min(p[2] / maxVal, 1),
  ])

  heatLayer = L.heatLayer(points, {
    radius: 38,
    blur: 25,
    maxZoom: 15,
    gradient: {
      0.2: '#00ffff',
      0.4: '#00ff00',
      0.6: '#ffff00',
      0.8: '#ff8000',
      1.0: '#ff0000',
    },
  }).addTo(map)
}

function renderStations() {
  if (!props.heatmapData?.stations?.length) return

  stationLayer = L.layerGroup().addTo(map)

  const stations = [...props.heatmapData.stations].sort(
    (a, b) => b.total - a.total
  )
  const maxTotal = stations[0]?.total || 1

  stations.forEach((station) => {
    const ratio = station.total / maxTotal
    const size = 10 + ratio * 25

    const color = ratio > 0.7
      ? '#f5222d'
      : ratio > 0.4
      ? '#fa8c16'
      : ratio > 0.15
      ? '#52c41a'
      : '#1890ff'

    const marker = L.circleMarker([station.lat, station.lng], {
      radius: size,
      fillColor: color,
      color: '#fff',
      weight: 2,
      opacity: 1,
      fillOpacity: 0.75,
    })

    marker.bindPopup(
      `<div style="padding:8px;min-width:160px">
        <div style="font-weight:600;font-size:14px;margin-bottom:6px;color:#262626">${station.name}</div>
        <div style="font-size:13px;color:#595959;line-height:1.8">
          <div>上车客流：<span style="color:#1890ff;font-weight:600">${station.boardings}</span> 人次</div>
          <div>下车客流：<span style="color:#52c41a;font-weight:600">${station.alightings}</span> 人次</div>
          <div>总客流量：<span style="color:#f5222d;font-weight:600">${station.total}</span> 人次</div>
        </div>
      </div>`
    )

    marker.addTo(stationLayer)
  })
}

function renderODLines() {
  if (!props.heatmapData?.od_lines?.length) return
  if (!props.heatmapData?.stations?.length) return

  odLineLayer = L.layerGroup().addTo(map)

  const stationMap = {}
  props.heatmapData.stations.forEach((s) => {
    stationMap[s.name] = s
  })

  const lines = [...props.heatmapData.od_lines].sort((a, b) => b.count - a.count)
  const maxCount = lines[0]?.count || 1

  const colors = [
    '#f5222d',
    '#fa541c',
    '#fa8c16',
    '#faad14',
    '#1890ff',
    '#52c41a',
  ]

  lines.forEach((line, idx) => {
    const ratio = line.count / maxCount
    const weight = 1.5 + ratio * 6
    const opacity = 0.3 + ratio * 0.6
    const color = colors[idx % colors.length]

    const latlngs = [
      [line.from_coord[0], line.from_coord[1]],
      [line.to_coord[0], line.to_coord[1]],
    ]

    const midLat = (latlngs[0][0] + latlngs[1][0]) / 2
    const midLng = (latlngs[0][1] + latlngs[1][1]) / 2
    const dx = latlngs[1][1] - latlngs[0][1]
    const dy = latlngs[1][0] - latlngs[0][0]
    const perpLat = midLat + dx * 0.15
    const perpLng = midLng - dy * 0.15

    const curvedLine = L.polyline(
      [latlngs[0], [perpLat, perpLng], latlngs[1]],
      {
        color,
        weight,
        opacity,
        smoothFactor: 1.5,
      }
    )

    curvedLine.bindPopup(
      `<div style="padding:6px;min-width:140px">
        <div style="font-weight:600;font-size:13px;margin-bottom:4px;color:#262626">
          ${line.from} → ${line.to}
        </div>
        <div style="font-size:12px;color:#595959">
          客流量：<span style="color:#1890ff;font-weight:600">${line.count}</span> 人次
        </div>
      </div>`
    )

    curvedLine.addTo(odLineLayer)
  })

  Object.keys(stationMap).forEach((name) => {
    const s = stationMap[name]
    L.circleMarker([s.lat, s.lng], {
      radius: 5,
      fillColor: '#595959',
      color: '#fff',
      weight: 1,
      fillOpacity: 0.8,
    }).addTo(odLineLayer)
  })
}

function renderMap() {
  if (!map || !props.heatmapData) return

  clearLayers()

  if (viewMode.value === 'heatmap') {
    renderHeatmap()
  } else if (viewMode.value === 'stations') {
    renderStations()
  } else if (viewMode.value === 'odlines') {
    renderODLines()
  }
}

watch(
  () => props.heatmapData,
  async () => {
    await nextTick()
    if (!map && mapEl.value) {
      initMap()
    } else {
      renderMap()
    }
  },
  { deep: true }
)

onMounted(async () => {
  await nextTick()
  if (mapEl.value && !map) {
    initMap()
  }
})

onBeforeUnmount(() => {
  if (emitTimer) clearTimeout(emitTimer)
  if (map) {
    map.remove()
    map = null
  }
})

defineExpose({ renderMap })
</script>

<style scoped>
.map-wrap {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.map-container {
  flex: 1;
  position: relative;
  min-height: 400px;
}

.map-canvas {
  position: absolute;
  inset: 0;
}

.time-control-overlay {
  position: absolute;
  left: 16px;
  right: 16px;
  bottom: 16px;
  z-index: 500;
  display: flex;
  justify-content: center;
  pointer-events: none;
}

.time-control-card {
  pointer-events: auto;
  background: rgba(255, 255, 255, 0.96);
  border-radius: 10px;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.15);
  padding: 14px 20px 12px;
  width: 100%;
  max-width: 640px;
  backdrop-filter: blur(6px);
}

.time-control-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}

.time-title {
  font-size: 14px;
  font-weight: 600;
  color: #262626;
}

.time-range-label {
  font-size: 15px;
  font-weight: 700;
  color: #1890ff;
  font-variant-numeric: tabular-nums;
}

.preset-buttons {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}

.preset-btn {
  padding: 4px 14px;
  border-radius: 14px;
  border: 1px solid #d9d9d9;
  background: #fff;
  cursor: pointer;
  font-size: 12px;
  color: #595959;
  transition: all 0.2s;
}

.preset-btn:hover {
  border-color: #1890ff;
  color: #1890ff;
}

.preset-btn.active {
  background: #1890ff;
  border-color: #1890ff;
  color: #fff;
}

.dual-slider {
  position: relative;
  height: 28px;
  margin: 0 6px;
}

.slider-track {
  position: absolute;
  top: 12px;
  left: 0;
  right: 0;
  height: 4px;
  border-radius: 2px;
  background: #e8e8e8;
}

.slider-range {
  position: absolute;
  top: 12px;
  height: 4px;
  border-radius: 2px;
  background: linear-gradient(90deg, #69c0ff, #1890ff);
}

.slider {
  position: absolute;
  top: 4px;
  left: 0;
  right: 0;
  width: 100%;
  height: 20px;
  margin: 0;
  background: none;
  pointer-events: none;
  -webkit-appearance: none;
  appearance: none;
}

.slider::-webkit-slider-thumb {
  -webkit-appearance: none;
  appearance: none;
  pointer-events: auto;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: #fff;
  border: 2px solid #1890ff;
  box-shadow: 0 1px 4px rgba(24, 144, 255, 0.4);
  cursor: pointer;
  transition: transform 0.1s;
}

.slider::-webkit-slider-thumb:hover {
  transform: scale(1.2);
}

.slider::-moz-range-thumb {
  pointer-events: auto;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: #fff;
  border: 2px solid #1890ff;
  box-shadow: 0 1px 4px rgba(24, 144, 255, 0.4);
  cursor: pointer;
}

.slider::-moz-range-track {
  background: none;
}

.hour-ticks {
  display: flex;
  justify-content: space-between;
  margin-top: 2px;
  padding: 0 6px;
  font-size: 10px;
  color: #bfbfbf;
}

.time-footer {
  margin-top: 8px;
  display: flex;
  justify-content: center;
}

.filtered-trips {
  font-size: 12px;
  color: #8c8c8c;
  display: flex;
  align-items: center;
  gap: 6px;
}

.loading-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #1890ff;
  animation: pulse 1s ease-in-out infinite;
}

@keyframes pulse {
  0%, 100% { opacity: 0.3; }
  50% { opacity: 1; }
}
</style>
