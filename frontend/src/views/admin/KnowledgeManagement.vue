<template>
  <div class="knowledge-page">
    <div class="page-header">
      <h3>知识库管理</h3>
      <el-button type="primary" @click="openAddModal">新增FAQ</el-button>
    </div>

    <div class="search-bar">
      <el-input v-model="keyword" placeholder="搜索问题或答案" style="width: 200px" />
      <el-select v-model="category" placeholder="选择类目">
        <el-option label="全部" value="all" />
        <el-option v-for="cat in categories" :key="cat" :label="cat" :value="cat" />
      </el-select>
      <el-button type="primary" @click="loadFAQs">搜索</el-button>
      <el-button @click="handleImport">批量导入</el-button>
      <input ref="fileInput" type="file" accept=".md,.json" style="display: none" @change="onFileSelect" />
    </div>

    <el-table :data="tableData" border>
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column prop="question" label="问题" min-width="200" />
      <el-table-column prop="answer" label="答案" min-width="300" show-overflow-tooltip />
      <el-table-column prop="category" label="类目" width="80" />
      <el-table-column prop="updated_at" label="更新时间" width="160" />
      <el-table-column label="操作" width="150">
        <template #default="{ row }">
          <el-button size="small" @click="openEditModal(row)">编辑</el-button>
          <el-button size="small" type="danger" @click="handleDelete(row.id)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-pagination
      @size-change="handleSizeChange"
      @current-change="handleCurrentChange"
      :current-page="page"
      :page-sizes="[5, 10, 20]"
      :page-size="size"
      :total="total"
      layout="total, sizes, prev, pager, next"
    />

    <div class="search-test">
      <h4>测试检索</h4>
      <el-input v-model="searchQuery" placeholder="输入问题测试检索效果" style="width: 300px" />
      <el-button type="primary" @click="testSearch">检索测试</el-button>
      <el-table v-if="searchResults.length" :data="searchResults" border>
        <el-table-column prop="question" label="问题" />
        <el-table-column prop="answer" label="答案" min-width="300" show-overflow-tooltip />
        <el-table-column prop="score" label="匹配度" width="100">
          <template #default="{ row }">
            <el-progress :percentage="Math.round(row.score * 100)" :color="getScoreColor(row.score)" />
          </template>
        </el-table-column>
      </el-table>
    </div>

    <el-dialog v-model="dialogVisible" :title="isEdit ? '编辑FAQ' : '新增FAQ'" width="500px">
      <el-form :model="form" label-width="80px">
        <el-form-item label="问题">
          <el-input v-model="form.question" placeholder="请输入问题" />
        </el-form-item>
        <el-form-item label="答案">
          <el-input v-model="form.answer" type="textarea" :rows="4" placeholder="请输入答案" />
        </el-form-item>
        <el-form-item label="类目">
          <el-select v-model="form.category">
            <el-option v-for="cat in categories" :key="cat" :label="cat" :value="cat" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="saveFAQ">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import {
  mockGetFAQs,
  mockAddFAQ,
  mockUpdateFAQ,
  mockDeleteFAQ,
  mockSearchFAQ,
  categories,
} from '@/api/knowledge.mock'
import type { FAQItem, FAQSearchResult } from '@/api/knowledge.mock'

const keyword = ref('')
const category = ref('all')
const page = ref(1)
const size = ref(10)
const total = ref(0)
const tableData = ref<FAQItem[]>([])
const dialogVisible = ref(false)
const isEdit = ref(false)
const editingId = ref('')
const form = ref({
  question: '',
  answer: '',
  category: '售后',
})
const searchQuery = ref('')
const searchResults = ref<FAQSearchResult[]>([])
const fileInput = ref<HTMLInputElement | null>(null)

function loadFAQs() {
  const result = mockGetFAQs(page.value, size.value, keyword.value, category.value)
  tableData.value = result.items
  total.value = result.total
}

function handleSizeChange(val: number) {
  size.value = val
  loadFAQs()
}

function handleCurrentChange(val: number) {
  page.value = val
  loadFAQs()
}

function openAddModal() {
  isEdit.value = false
  editingId.value = ''
  form.value = { question: '', answer: '', category: '售后' }
  dialogVisible.value = true
}

function openEditModal(row: FAQItem) {
  isEdit.value = true
  editingId.value = row.id
  form.value = {
    question: row.question,
    answer: row.answer,
    category: row.category,
  }
  dialogVisible.value = true
}

function saveFAQ() {
  if (!form.value.question.trim() || !form.value.answer.trim()) {
    ElMessage.warning('请填写问题和答案')
    return
  }
  if (isEdit.value) {
    const result = mockUpdateFAQ(editingId.value, form.value)
    if (result) {
      ElMessage.success('修改成功')
      dialogVisible.value = false
      loadFAQs()
    } else {
      ElMessage.error('修改失败')
    }
  } else {
    mockAddFAQ(form.value)
    ElMessage.success('添加成功')
    dialogVisible.value = false
    loadFAQs()
  }
}

function handleDelete(id: string) {
  if (mockDeleteFAQ(id)) {
    ElMessage.success('删除成功')
    loadFAQs()
  } else {
    ElMessage.error('删除失败')
  }
}

function handleImport() {
  fileInput.value?.click()
}

function onFileSelect(event: Event) {
  const target = event.target as HTMLInputElement
  const file = target.files?.[0]
  if (file) {
    ElMessage.success(`已选择文件：${file.name}（模拟导入成功）`)
    loadFAQs()
  }
  target.value = ''
}

function testSearch() {
  if (!searchQuery.value.trim()) {
    ElMessage.warning('请输入检索问题')
    return
  }
  searchResults.value = mockSearchFAQ(searchQuery.value)
}

function getScoreColor(score: number): string {
  if (score >= 0.8) return '#67c23a'
  if (score >= 0.6) return '#e6a23c'
  return '#f56c6c'
}

loadFAQs()
</script>

<style scoped>
.knowledge-page {
  padding: 20px;
}
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}
.search-bar {
  display: flex;
  gap: 10px;
  margin-bottom: 20px;
  align-items: center;
}
.search-test {
  margin-top: 30px;
  padding-top: 20px;
  border-top: 1px solid #eee;
}
</style>
