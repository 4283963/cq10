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
    <div ref="mapEl" class="map-container"></div>
  </div>
</template>

<script setup>
import { ref, onMounted, watch, nextTick, onBeforeUnmount } from 'vue'
import L from 'leaflet'
import 'leaflet.heat'

const props = defineProps({
  heatmapData: {
    type: Object,
    default: () => null,
  },
})

const mapEl = ref(null)
let map = null
let heatLayer = null
let stationLayer = null
let odLineLayer = null
const viewMode = ref('heatmap')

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

  const points = props.heatmapData.heat_points.map((p) => [
    p[0],
    p[1],
    Math.min(p[2] / 10, 1),
  ])

  heatLayer = L.heatLayer(points, {
    radius: 35,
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
</style>
