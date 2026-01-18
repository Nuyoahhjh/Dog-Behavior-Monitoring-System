<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import axios from 'axios'
import { Picture, Refresh, VideoPlay, VideoPause } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'

const API_BASE = 'http://localhost:8002'
const alerts = ref([])
const loading = ref(false)
const autoRefresh = ref(true)
const timer = ref(null)
const dateRange = ref([]) // 日期范围

const fetchAlerts = async () => {
  loading.value = true
  try {
    let url = `${API_BASE}/api/alerts?limit=100`
    
    // 如果选择了日期
    if (dateRange.value && dateRange.value.length === 2) {
      const start = dateRange.value[0].toISOString().split('T')[0]
      const end = dateRange.value[1].toISOString().split('T')[0]
      url += `&start_date=${start}&end_date=${end}`
    }
    
    const response = await axios.get(url)
    alerts.value = response.data
  } catch (error) {
    ElMessage.error('获取报警数据失败')
    console.error(error)
  } finally {
    loading.value = false
  }
}

// 监听日期变化，自动刷新并关闭自动轮询（避免干扰历史查询）
const onDateChange = (val) => {
  if (val) {
    autoRefresh.value = false
    stopTimer()
    ElMessage.info('进入历史查询模式，自动刷新已暂停')
  }
  fetchAlerts()
}

const toggleAutoRefresh = () => {
  autoRefresh.value = !autoRefresh.value
  if (autoRefresh.value) {
    startTimer()
    ElMessage.success('自动刷新已开启')
  } else {
    stopTimer()
    ElMessage.info('自动刷新已关闭')
  }
}

const startTimer = () => {
  stopTimer()
  timer.value = setInterval(fetchAlerts, 5000)
}

const stopTimer = () => {
  if (timer.value) {
    clearInterval(timer.value)
    timer.value = null
  }
}

const getImageUrl = (path) => {
  if (!path) return ''
  return `${API_BASE}/images/${path}`
}

const formatBehaviors = (behaviorsStr) => {
  try {
    // 假设后端存的是 Python list string representation
    // 简单的处理: 去掉 [' ']
    return behaviorsStr.replace(/[\[\]']/g, '').split(',').filter(s => s.trim())
  } catch (e) {
    return [behaviorsStr]
  }
}

onMounted(() => {
  fetchAlerts()
  if (autoRefresh.value) {
    startTimer()
  }
})

onUnmounted(() => {
  stopTimer()
})
</script>

<template>
  <div class="common-layout">
    <el-container>
      <el-header class="app-header">
        <div class="logo">🐕 狗狗监控报警中心</div>
        <div class="actions">
          <!-- 日期筛选 -->
          <el-date-picker
            v-model="dateRange"
            type="daterange"
            range-separator="至"
            start-placeholder="开始日期"
            end-placeholder="结束日期"
            :shortcuts="[
              { text: '最近一周', value: () => { const end = new Date(); const start = new Date(); start.setTime(start.getTime() - 3600 * 1000 * 24 * 7); return [start, end] } },
              { text: '最近一个月', value: () => { const end = new Date(); const start = new Date(); start.setTime(start.getTime() - 3600 * 1000 * 24 * 30); return [start, end] } }
            ]"
            @change="onDateChange"
            style="margin-right: 20px"
          />

          <el-button 
            :type="autoRefresh ? 'success' : 'info'" 
            :icon="autoRefresh ? VideoPlay : VideoPause"
            circle
            @click="toggleAutoRefresh"
            title="自动刷新"
          />
          <el-button :icon="Refresh" circle @click="fetchAlerts" title="手动刷新" />
        </div>
      </el-header>
      
      <el-main>
        <div v-if="alerts.length === 0" class="empty-state">
          <el-empty description="暂无报警记录，狗狗很乖哦~" />
        </div>

        <el-timeline v-else>
          <el-timeline-item
            v-for="alert in alerts"
            :key="alert.id"
            :timestamp="alert.timestamp"
            placement="top"
            type="danger"
            size="large"
          >
            <el-card class="alert-card">
              <div class="alert-content">
                <div class="alert-image">
                  <el-image 
                    :src="getImageUrl(alert.image_path)" 
                    :preview-src-list="[getImageUrl(alert.image_path)]"
                    fit="cover"
                    class="thumbnail"
                  >
                    <template #error>
                      <div class="image-slot">
                        <el-icon><Picture /></el-icon>
                      </div>
                    </template>
                  </el-image>
                </div>
                <div class="alert-info">
                  <h3>🚨 检测到高风险行为</h3>
                  <div class="tags">
                    <el-tag 
                      v-for="(b, idx) in formatBehaviors(alert.behaviors)" 
                      :key="idx" 
                      type="danger" 
                      effect="dark"
                      class="mb-2"
                    >
                      {{ b }}
                    </el-tag>
                  </div>
                  <div class="details">
                    <p>详情数据: {{ alert.details }}</p>
                  </div>
                </div>
              </div>
            </el-card>
          </el-timeline-item>
        </el-timeline>
      </el-main>
    </el-container>
  </div>
</template>

<style scoped>
.app-header {
  background-color: #F56C6C;
  color: white;
  line-height: 60px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0 20px;
}

.logo {
  font-size: 24px;
  font-weight: bold;
}

.alert-card {
  margin-bottom: 10px;
}

.alert-content {
  display: flex;
  gap: 20px;
}

.alert-image {
  flex-shrink: 0;
  width: 200px;
  height: 150px;
}

.thumbnail {
  width: 100%;
  height: 100%;
  border-radius: 4px;
}

.alert-info {
  flex-grow: 1;
}

.image-slot {
  display: flex;
  justify-content: center;
  align-items: center;
  width: 100%;
  height: 100%;
  background: #f5f7fa;
  color: #909399;
  font-size: 30px;
}

.mb-2 {
  margin-bottom: 5px;
  margin-right: 5px;
}

.details {
  margin-top: 10px;
  color: #666;
  font-size: 12px;
  word-break: break-all;
}
</style>
