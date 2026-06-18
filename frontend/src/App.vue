<template>
  <div class="app-container">
    <header class="app-header">
      <h1>🚍 城市微循环公交客流分析平台</h1>
      <div class="header-tools">
        <input
          ref="fileInput"
          type="file"
          accept=".csv"
          class="file-input-hidden"
          @change="handleFileSelect"
        />
        <button class="upload-btn" @click="triggerUpload">
          <span>📁</span>
          <span>上传 CSV 数据</span>
        </button>
        <button class="sample-btn" @click="downloadSample">
          <span>⬇️</span>
          <span>下载示例数据</span>
        </button>
      </div>
    </header>

    <main class="main-content">
      <div class="map-panel">
        <MapView
          ref="mapViewRef"
          :heatmap-data="heatmapData"
          :loading-time="loadingTime"
          @time-range-change="handleTimeRangeChange"
        />
      </div>

      <div class="side-panel">
        <div class="stats-card">
          <div class="panel-header" style="padding: 0 0 12px 0; border-bottom: 1px solid #f0f0f0;">
            <h3>数据概览</h3>
          </div>
          <div class="stats-grid">
            <div class="stat-item">
              <div class="stat-label">刷卡记录</div>
              <div class="stat-value">{{ uploadInfo?.total_records || 0 }}</div>
            </div>
            <div class="stat-item">
              <div class="stat-label">站点数量</div>
              <div class="stat-value">{{ uploadInfo?.total_stations || 0 }}</div>
            </div>
            <div class="stat-item">
              <div class="stat-label">出行人次</div>
              <div class="stat-value">{{ odData?.total_trips || 0 }}</div>
            </div>
            <div class="stat-item">
              <div class="stat-label">平均行程</div>
              <div class="stat-value">{{ odData?.avg_trip_minutes || 0 }}<span style="font-size:14px;font-weight:400;margin-left:2px">分</span></div>
            </div>
          </div>
          <div v-if="uploadInfo?.date_range" style="margin-top:12px;font-size:12px;color:#8c8c8c">
            数据时段：{{ uploadInfo.date_range.start }} ~ {{ uploadInfo.date_range.end }}
          </div>
          <div v-if="!uploadInfo" class="status-msg" style="padding:16px 0 4px 0">
            请上传 CSV 数据文件开始分析
          </div>
        </div>

        <div class="chart-card">
          <ODChart ref="chartRef" :od-data="odData" />
        </div>

        <div class="stats-card" v-if="odData?.top_od_routes?.length" style="padding-bottom:4px">
          <div class="panel-header" style="padding: 0 0 12px 0; border-bottom: 1px solid #f0f0f0;">
            <h3>热门 OD 线路 TOP10</h3>
          </div>
          <div class="top-routes-list" style="padding:4px 0">
            <div
              v-for="(route, idx) in odData.top_od_routes"
              :key="idx"
              class="route-item"
            >
              <div class="route-info">
                <span style="background:#1890ff;color:#fff;border-radius:10px;padding:1px 8px;font-size:11px;font-weight:600">
                  {{ idx + 1 }}
                </span>
                <span>{{ route.from }}</span>
                <span class="route-arrow">→</span>
                <span>{{ route.to }}</span>
              </div>
              <span class="route-count">{{ route.count }} 人次</span>
            </div>
          </div>
        </div>
      </div>
    </main>

    <div v-if="loading" class="loading-overlay">
      <div class="loading-box">
        <div class="spinner"></div>
        <div style="font-size:14px;color:#595959">{{ loadingText }}</div>
      </div>
    </div>

    <div v-if="toast.show" :class="['toast', toast.type]">
      {{ toast.message }}
    </div>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import axios from 'axios'
import MapView from './components/MapView.vue'
import ODChart from './components/ODChart.vue'

const fileInput = ref(null)
const mapViewRef = ref(null)
const chartRef = ref(null)

const loading = ref(false)
const loadingText = ref('处理中...')
const loadingTime = ref(false)
const toast = reactive({ show: false, message: '', type: 'success' })

const uploadInfo = ref(null)
const odData = ref(null)
const heatmapData = ref(null)
const currentTimeRange = ref({ start_hour: 7, end_hour: 9 })

let timeFetchController = null

function showToast(msg, type = 'success') {
  toast.message = msg
  toast.type = type
  toast.show = true
  setTimeout(() => {
    toast.show = false
  }, 3000)
}

function triggerUpload() {
  fileInput.value?.click()
}

async function handleFileSelect(e) {
  const file = e.target.files?.[0]
  if (!file) return

  if (!file.name.endsWith('.csv')) {
    showToast('只支持 CSV 文件格式', 'error')
    return
  }

  loading.value = true
  loadingText.value = '正在上传并解析数据...'

  try {
    const formData = new FormData()
    formData.append('file', file)

    const res = await axios.post('/api/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })

    uploadInfo.value = res.data

    showToast(res.data.message || '数据上传成功')

    await loadAnalysisData()
  } catch (err) {
    const msg = err.response?.data?.detail || err.message || '上传失败'
    showToast(msg, 'error')
  } finally {
    loading.value = false
    if (fileInput.value) fileInput.value.value = ''
  }
}

async function loadAnalysisData() {
  loading.value = true
  loadingText.value = '正在计算 OD 矩阵...'

  try {
    const odRes = await axios.get('/api/od-matrix')
    odData.value = odRes.data

    await fetchHeatmapByTime(currentTimeRange.value)
  } catch (err) {
    const msg = err.response?.data?.detail || err.message || '分析失败'
    showToast(msg, 'error')
  } finally {
    loading.value = false
  }
}

async function fetchHeatmapByTime(range) {
  if (!uploadInfo.value) return

  loadingTime.value = true

  if (timeFetchController) {
    timeFetchController.abort()
  }
  const controller = new AbortController()
  timeFetchController = controller

  try {
    const res = await axios.get('/api/heatmap', {
      params: {
        start_hour: range.start_hour,
        end_hour: range.end_hour,
      },
      signal: controller.signal,
    })
    heatmapData.value = res.data
  } catch (err) {
    if (err.name !== 'CanceledError' && err.code !== 'ERR_CANCELED') {
      const msg = err.response?.data?.detail || err.message || '热力图加载失败'
      showToast(msg, 'error')
    }
  } finally {
    if (timeFetchController === controller) {
      timeFetchController = null
      loadingTime.value = false
    }
  }
}

let timeDebounceTimer = null
function handleTimeRangeChange(range) {
  currentTimeRange.value = range
  if (timeDebounceTimer) clearTimeout(timeDebounceTimer)
  timeDebounceTimer = setTimeout(() => {
    fetchHeatmapByTime(range)
    timeDebounceTimer = null
  }, 250)
}

async function downloadSample() {
  loading.value = true
  loadingText.value = '生成示例数据...'

  try {
    const res = await axios.get('/api/sample-data', {
      responseType: 'blob',
    })

    const url = window.URL.createObjectURL(new Blob([res.data]))
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', 'sample_bus_data.csv')
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.URL.revokeObjectURL(url)

    showToast('示例数据已下载，可上传测试')
  } catch (err) {
    showToast(err.message || '下载失败', 'error')
  } finally {
    loading.value = false
  }
}
</script>
