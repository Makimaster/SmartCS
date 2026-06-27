<template>
  <div class="dashboard-page">
    <div class="page-header">
      <h3>数据看板</h3>
      <div class="time-filter">
        <el-radio-group v-model="timeRange" @change="loadData">
          <el-radio-button label="hour">今日（按小时）</el-radio-button>
          <el-radio-button label="day">本周（按天）</el-radio-button>
        </el-radio-group>
      </div>
    </div>

    <el-alert
      class="metric-source-alert"
      type="info"
      show-icon
      :closable="false"
      title="当前看板为联调口径：部分指标来自订单、工单、Redis 会话统计或兜底估算；企业级真实运营口径需接入会话、消息、情感、满意度与转人工事件表。"
    />

    <div class="stats-cards">
      <el-card class="stat-card">
        <div class="stat-icon conversation">
          <ChatDotRound />
        </div>
        <div class="stat-info">
          <div class="stat-value">{{ stats.today_conversations }}</div>
          <div class="stat-label">今日对话总量</div>
        </div>
      </el-card>
      <el-card class="stat-card">
        <div class="stat-icon success">
          <CircleCheck />
        </div>
        <div class="stat-info">
          <div class="stat-value">{{ stats.auto_solve_rate.toFixed(1) }}%</div>
          <div class="stat-label">自动解决率</div>
        </div>
      </el-card>
      <el-card class="stat-card">
        <div class="stat-icon response">
          <Clock />
        </div>
        <div class="stat-info">
          <div class="stat-value">{{ formatTime(stats.avg_response_time) }}</div>
          <div class="stat-label">平均响应时间</div>
        </div>
      </el-card>
      <el-card class="stat-card">
        <div class="stat-icon satisfaction">
          <User />
        </div>
        <div class="stat-info">
          <div class="stat-value">{{ stats.satisfaction_score.toFixed(1) }}分</div>
          <div class="stat-label">用户满意度</div>
        </div>
      </el-card>
    </div>

    <div class="charts-grid">
      <el-card class="chart-card">
        <template #header>对话量趋势</template>
        <div ref="trendChartRef" class="chart-container"></div>
      </el-card>
      <el-card class="chart-card">
        <template #header>意图分布</template>
        <div ref="intentChartRef" class="chart-container"></div>
      </el-card>
      <el-card class="chart-card full-width">
        <template #header>热点问题 Top 10</template>
        <div ref="hotQuestionsChartRef" class="chart-container"></div>
      </el-card>
      <el-card class="chart-card full-width">
        <template #header>情感趋势</template>
        <div ref="sentimentChartRef" class="chart-container"></div>
      </el-card>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, watch, onUnmounted } from 'vue'
import { use } from 'echarts/core'
import { LineChart, PieChart, BarChart } from 'echarts/charts'
import {
  GridComponent,
  LegendComponent,
  MarkLineComponent,
  TooltipComponent,
} from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import { init, graphic, type ECharts } from 'echarts/core'
import { ChatDotRound, CircleCheck, Clock, User } from '@element-plus/icons-vue'
import { dashboardApi } from '@/api/dashboard'

use([
  LineChart,
  PieChart,
  BarChart,
  GridComponent,
  LegendComponent,
  MarkLineComponent,
  TooltipComponent,
  CanvasRenderer,
])

interface OverviewStats {
  today_conversations: number
  auto_solve_rate: number
  avg_response_time: number
  satisfaction_score: number
}

const timeRange = ref('day')
const stats = ref<OverviewStats>({
  today_conversations: 0,
  auto_solve_rate: 0,
  avg_response_time: 0,
  satisfaction_score: 0,
})

const trendChartRef = ref<HTMLDivElement | null>(null)
const intentChartRef = ref<HTMLDivElement | null>(null)
const hotQuestionsChartRef = ref<HTMLDivElement | null>(null)
const sentimentChartRef = ref<HTMLDivElement | null>(null)

let trendChart: ECharts | null = null
let intentChart: ECharts | null = null
let hotQuestionsChart: ECharts | null = null
let sentimentChart: ECharts | null = null

function formatTime(ms: number): string {
  if (ms < 1000) return `${ms}ms`
  return `${(ms / 1000).toFixed(1)}s`
}

async function loadData() {
  const [overviewRes, trendRes, intentRes, hotRes, sentimentRes] = await Promise.all([
    dashboardApi.overview(),
    dashboardApi.trends(timeRange.value),
    dashboardApi.intents(),
    dashboardApi.hotQuestions(10),
    dashboardApi.sentimentTrend(),
  ])
  // axios interceptor 已解包，直接取值
  stats.value = overviewRes as unknown as OverviewStats
  renderTrendChart((trendRes as any).labels, (trendRes as any).values)
  renderIntentChart((intentRes as any).distribution || [])
  renderHotQuestionsChart((hotRes as any).questions || [])
  renderSentimentChart((sentimentRes as any).labels, (sentimentRes as any).scores)
}

function renderTrendChart(labels: string[], values: number[]) {
  if (!trendChartRef.value) return
  if (!trendChart) {
    trendChart = init(trendChartRef.value)
  }
  trendChart.setOption({
    tooltip: { trigger: 'axis', formatter: '{b}: {c} 次对话' },
    grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
    xAxis: {
      type: 'category',
      data: labels,
      axisLabel: { interval: timeRange.value === 'hour' ? 2 : 0, rotate: timeRange.value === 'hour' ? 45 : 0 },
    },
    yAxis: { type: 'value', name: '对话量' },
    series: [{
      data: values,
      type: 'line',
      smooth: true,
      areaStyle: { color: new graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: 'rgba(64, 158, 255, 0.3)' }, { offset: 1, color: 'rgba(64, 158, 255, 0.05)' }]) },
      lineStyle: { color: '#409eff', width: 2 },
      itemStyle: { color: '#409eff' },
    }],
  })
}

function renderIntentChart(data: { name: string; value: number }[]) {
  if (!intentChartRef.value) return
  if (!intentChart) {
    intentChart = init(intentChartRef.value)
  }
  intentChart.setOption({
    tooltip: {
      trigger: 'item',
      formatter: '{b}: {c}% ({d}%)',
    },
    legend: {
      orient: 'vertical',
      right: '5%',
      top: 'center',
    },
    series: [
      {
        type: 'pie',
        radius: ['40%', '70%'],
        center: ['40%', '50%'],
        avoidLabelOverlap: false,
        itemStyle: {
          borderRadius: 8,
          borderColor: '#fff',
          borderWidth: 2,
        },
        label: {
          show: false,
          position: 'center',
        },
        emphasis: {
          label: {
            show: true,
            fontSize: 16,
            fontWeight: 'bold',
          },
        },
        labelLine: {
          show: false,
        },
        data,
      },
    ],
    color: ['#409eff', '#67c23a', '#e6a23c', '#f56c6c', '#909399'],
  })
}

function renderHotQuestionsChart(data: { question: string; count: number }[]) {
  if (!hotQuestionsChartRef.value) return
  if (!hotQuestionsChart) {
    hotQuestionsChart = init(hotQuestionsChartRef.value)
  }
  hotQuestionsChart.setOption({
    tooltip: {
      trigger: 'axis',
      axisPointer: {
        type: 'shadow',
      },
      formatter: '{b}<br/>提问次数: {c}',
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '3%',
      containLabel: true,
    },
    xAxis: {
      type: 'value',
      name: '提问次数',
    },
    yAxis: {
      type: 'category',
      data: data.map(d => d.question),
      axisLabel: {
        interval: 0,
        width: 150,
        overflow: 'truncate',
      },
    },
    series: [
      {
        type: 'bar',
        data: data.map(d => d.count),
        barWidth: '50%',
        itemStyle: {
          borderRadius: [0, 6, 6, 0],
          color: new graphic.LinearGradient(0, 0, 1, 0, [
            { offset: 0, color: '#409eff' },
            { offset: 1, color: '#66b1ff' },
          ]),
        },
      },
    ],
  })
}

function renderSentimentChart(labels: string[], scores: number[]) {
  if (!sentimentChartRef.value) return
  if (!sentimentChart) {
    sentimentChart = init(sentimentChartRef.value)
  }
  sentimentChart.setOption({
    tooltip: {
      trigger: 'axis',
      formatter: '{b}: {c}分',
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '3%',
      containLabel: true,
    },
    xAxis: {
      type: 'category',
      data: labels,
      axisLabel: {
        interval: 2,
        rotate: 45,
      },
    },
    yAxis: {
      type: 'value',
      name: '满意度',
      min: 60,
      max: 100,
    },
    series: [
      {
        data: scores,
        type: 'line',
        smooth: true,
        lineStyle: {
          color: '#67c23a',
          width: 2,
        },
        itemStyle: {
          color: '#67c23a',
        },
        areaStyle: {
          color: new graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(103, 194, 58, 0.3)' },
            { offset: 1, color: 'rgba(103, 194, 58, 0.05)' },
          ]),
        },
        markLine: {
          silent: true,
          data: [
            {
              yAxis: 80,
              lineStyle: { color: '#e6a23c', type: 'dashed' },
              label: { formatter: '及格线', position: 'end' },
            },
          ],
        },
      },
    ],
  })
}

function handleResize() {
  trendChart?.resize()
  intentChart?.resize()
  hotQuestionsChart?.resize()
  sentimentChart?.resize()
}

onMounted(() => {
  loadData()
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  trendChart?.dispose()
  intentChart?.dispose()
  hotQuestionsChart?.dispose()
  sentimentChart?.dispose()
})

watch(timeRange, () => {
  loadData()
})
</script>

<style scoped>
.dashboard-page {
  padding: 20px;
}
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}
.metric-source-alert {
  margin-bottom: 20px;
}
.time-filter {
  margin-right: 20px;
}
.stats-cards {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
  margin-bottom: 20px;
}
.stat-card {
  display: flex;
  align-items: center;
  padding: 20px;
}
.stat-icon {
  width: 60px;
  height: 60px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 24px;
  color: #fff;
  margin-right: 16px;
}
.stat-icon.conversation {
  background: linear-gradient(135deg, #409eff, #66b1ff);
}
.stat-icon.success {
  background: linear-gradient(135deg, #67c23a, #85ce61);
}
.stat-icon.response {
  background: linear-gradient(135deg, #e6a23c, #ebb563);
}
.stat-icon.satisfaction {
  background: linear-gradient(135deg, #909399, #b1b3b8);
}
.stat-info {
  flex: 1;
}
.stat-value {
  font-size: 28px;
  font-weight: 600;
  color: #303133;
}
.stat-label {
  font-size: 14px;
  color: #909399;
  margin-top: 4px;
}
.charts-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 16px;
}
.chart-card {
  height: 350px;
}
.chart-card.full-width {
  grid-column: span 2;
}
.chart-container {
  width: 100%;
  height: calc(100% - 48px);
}
</style>
