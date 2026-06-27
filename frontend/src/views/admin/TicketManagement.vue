<template>
  <div class="ticket-page">
    <div class="page-header">
      <h3>工单管理</h3>
    </div>

    <div class="filter-bar">
      <el-select v-model="statusFilter" placeholder="状态筛选">
        <el-option label="全部" value="all" />
        <el-option label="待处理" value="pending" />
        <el-option label="处理中" value="processing" />
        <el-option label="已完成" value="completed" />
      </el-select>
    </div>

    <el-table :data="tableData" border>
      <el-table-column prop="id" label="工单编号" width="100" />
      <el-table-column prop="order_id" label="关联订单" width="120" />
      <el-table-column prop="user_name" label="用户" width="80" />
      <el-table-column prop="user_phone" label="手机号" width="120" />
      <el-table-column prop="type" label="类型" width="80">
        <template #default="{ row }">
          <el-tag :type="getTypeTag(row.type)">{{ getTypeLabel(row.type) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="status" label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="getStatusTag(row.status)">{{ getStatusLabel(row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="sentiment" label="情感分" width="100">
        <template #default="{ row }">
          <el-rate :value="row.sentiment" disabled show-score score-template="{value}分" />
        </template>
      </el-table-column>
      <el-table-column prop="created_at" label="创建时间" width="160" />
      <el-table-column label="操作" width="150">
        <template #default="{ row }">
          <el-button size="small" @click="openDetail(row)">详情</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="detailVisible" :title="'工单详情 - ' + currentTicket?.id" width="600px">
      <div v-if="currentTicket" class="ticket-detail">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="工单编号">{{ currentTicket.id }}</el-descriptions-item>
          <el-descriptions-item label="关联订单">{{ currentTicket.order_id }}</el-descriptions-item>
          <el-descriptions-item label="用户姓名">{{ currentTicket.user_name }}</el-descriptions-item>
          <el-descriptions-item label="联系电话">{{ currentTicket.user_phone }}</el-descriptions-item>
          <el-descriptions-item label="工单类型">
            <el-tag :type="getTypeTag(currentTicket.type)">{{ getTypeLabel(currentTicket.type) }}</el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="当前状态">
            <el-tag :type="getStatusTag(currentTicket.status)">{{ getStatusLabel(currentTicket.status) }}</el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="情感分析" span="2">
            <el-rate :value="currentTicket.sentiment" disabled show-score score-template="{value}分" />
            <span style="margin-left: 10px">{{ getSentimentText(currentTicket.sentiment) }}</span>
          </el-descriptions-item>
          <el-descriptions-item label="对话摘要" span="2">
            <div style="white-space: pre-wrap">{{ currentTicket.summary }}</div>
          </el-descriptions-item>
          <el-descriptions-item label="问题描述" span="2">
            <div style="white-space: pre-wrap">{{ currentTicket.description }}</div>
          </el-descriptions-item>
          <el-descriptions-item label="创建时间">{{ currentTicket.created_at }}</el-descriptions-item>
          <el-descriptions-item label="更新时间">{{ currentTicket.updated_at }}</el-descriptions-item>
        </el-descriptions>

        <div v-if="currentTicket.status !== 'completed'" class="status-actions">
          <h4>状态流转</h4>
          <div class="action-buttons">
            <el-button
              v-if="currentTicket.status === 'pending'"
              type="primary"
              @click="updateStatus('processing')"
            >
              接单处理
            </el-button>
            <el-button
              v-if="currentTicket.status === 'processing'"
              type="success"
              @click="updateStatus('completed')"
            >
              完成处理
            </el-button>
          </div>
        </div>
      </div>
      <template #footer>
        <el-button @click="detailVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import { ElMessage } from 'element-plus/es/components/message/index.mjs'
import { businessApi } from '@/api/business'

interface TicketItem {
  id: string
  order_id: string
  user_name: string
  user_phone: string
  type: string
  status: string
  description: string
  sentiment: number
  summary: string
  created_at: string
  updated_at: string
}
const statusFilter = ref('all')
const tableData = ref<TicketItem[]>([])
const detailVisible = ref(false)
const currentTicket = ref<TicketItem | null>(null)

async function loadTickets() {
  const res = await businessApi.listTickets({ status: statusFilter.value })
  tableData.value = (res as any).items || []
}

function getTypeLabel(type: string): string {
  const labels: Record<string, string> = {
    return: '退货',
    exchange: '换货',
    refund: '退款',
    complaint: '投诉',
  }
  return labels[type] || type
}

function getTypeTag(type: string): string {
  const tags: Record<string, string> = {
    return: 'warning',
    exchange: 'info',
    refund: 'primary',
    complaint: 'danger',
  }
  return tags[type] || 'info'
}

function getStatusLabel(status: string): string {
  const labels: Record<string, string> = {
    pending: '待处理',
    processing: '处理中',
    completed: '已完成',
  }
  return labels[status] || status
}

function getStatusTag(status: string): string {
  const tags: Record<string, string> = {
    pending: 'danger',
    processing: 'warning',
    completed: 'success',
  }
  return tags[status] || 'info'
}

function getSentimentText(score: number): string {
  if (score <= 2) return '不满'
  if (score <= 3) return '一般'
  return '满意'
}

function openDetail(row: TicketItem) {
  currentTicket.value = row
  detailVisible.value = true
}

async function updateStatus(status: 'pending' | 'processing' | 'completed') {
  if (!currentTicket.value) return
  await businessApi.updateTicketStatus(Number(currentTicket.value.id), status)
  ElMessage.success(status === 'completed' ? '已完成处理' : '已接单处理')
  currentTicket.value.status = status
  loadTickets()
}

statusFilter.value = 'all'
loadTickets()

watch(statusFilter, () => {
  loadTickets()
})
</script>

<style scoped>
.ticket-page {
  padding: 20px;
}
.page-header {
  margin-bottom: 20px;
}
.filter-bar {
  margin-bottom: 20px;
  width: 200px;
}
.ticket-detail {
  margin-bottom: 20px;
}
.status-actions {
  margin-top: 20px;
  padding-top: 20px;
  border-top: 1px solid #eee;
}
.action-buttons {
  display: flex;
  gap: 10px;
  margin-top: 10px;
}
</style>
