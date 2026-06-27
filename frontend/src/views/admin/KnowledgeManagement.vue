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
      <el-button
        type="danger"
        :disabled="!selectedRows.length"
        @click="handleBatchDelete"
      >
        批量删除
      </el-button>
      <input ref="fileInput" type="file" accept=".md,.json" style="display: none" @change="onFileSelect" />
    </div>

    <div class="stats-bar">
      <el-tag type="info">总计 {{ stats.total }} 条</el-tag>
      <el-tag v-for="item in stats.categories" :key="item.name" type="success">
        {{ item.name }} {{ item.count }}
      </el-tag>
    </div>

    <el-table :data="tableData" border @selection-change="handleSelectionChange">
      <el-table-column type="selection" width="45" />
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column prop="question" label="问题" min-width="200" />
      <el-table-column prop="answer" label="答案" min-width="300" show-overflow-tooltip />
      <el-table-column prop="category" label="类目" width="80" />
      <el-table-column prop="source_file" label="来源文件" width="160" />
      <el-table-column label="操作" width="230">
        <template #default="{ row }">
          <el-button size="small" @click="openEditModal(row)">编辑</el-button>
          <el-button size="small" type="danger" @click="handleDelete(row.id)">删除</el-button>
          <el-button
            v-if="row.source_file"
            size="small"
            type="warning"
            @click="handleDeleteSource(row.source_file)"
          >
            删来源
          </el-button>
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
import { ElMessage } from 'element-plus/es/components/message/index.mjs'
import { knowledgeApi, type KnowledgeItem } from '@/api/knowledge'

const categories = ['产品', '物流', '售后', '支付', '其他']

const keyword = ref('')
const category = ref('all')
const page = ref(1)
const size = ref(10)
const total = ref(0)
const tableData = ref<KnowledgeItem[]>([])
const dialogVisible = ref(false)
const isEdit = ref(false)
const editingId = ref('')
const form = ref({
  question: '',
  answer: '',
  category: '售后',
})
const searchQuery = ref('')
const searchResults = ref<KnowledgeItem[]>([])
const selectedRows = ref<KnowledgeItem[]>([])
const fileInput = ref<HTMLInputElement | null>(null)
const stats = ref<{ total: number; categories: Array<{ name: string; count: number }> }>({
  total: 0,
  categories: [],
})

async function loadStats() {
  const result = await knowledgeApi.stats() as any
  const byCategory = result.by_category || {}
  stats.value = {
    total: result.total || 0,
    categories: Object.entries(byCategory).map(([name, count]) => ({
      name,
      count: Number(count),
    })),
  }
}

async function loadFAQs() {
  const selectedCategory = category.value === 'all' ? undefined : category.value
  if (keyword.value.trim()) {
    const result = await knowledgeApi.search(keyword.value, size.value, selectedCategory) as any
    const rows = (result.results || []).map((item: KnowledgeItem) => ({
      ...item,
      id: String(item.id || item.metadata?.id || item.metadata?.doc_id || item.question),
      source_file: item.metadata?.source_file || '',
    }))
    tableData.value = rows.slice((page.value - 1) * size.value, page.value * size.value)
    total.value = rows.length
    return
  }
  const result = await knowledgeApi.list({ page: page.value, size: size.value, category: selectedCategory }) as any
  tableData.value = (result.items || []).map((item: KnowledgeItem) => ({
    ...item,
    source_file: item.metadata?.source_file || '',
  }))
  total.value = result.total || 0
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

function openEditModal(row: KnowledgeItem) {
  isEdit.value = true
  editingId.value = row.id
  form.value = {
    question: row.question,
    answer: row.answer,
    category: row.category,
  }
  dialogVisible.value = true
}

async function saveFAQ() {
  if (!form.value.question.trim() || !form.value.answer.trim()) {
    ElMessage.warning('请填写问题和答案')
    return
  }
  if (isEdit.value) {
    await knowledgeApi.update(editingId.value, form.value)
    ElMessage.success('修改成功')
  } else {
    await knowledgeApi.create(form.value)
    ElMessage.success('添加成功')
  }
  dialogVisible.value = false
  loadFAQs()
  loadStats()
}

async function handleDelete(id: string) {
  await knowledgeApi.remove(id)
  ElMessage.success('删除成功')
  loadFAQs()
  loadStats()
}

function handleSelectionChange(rows: KnowledgeItem[]) {
  selectedRows.value = rows
}

async function handleBatchDelete() {
  const ids = selectedRows.value.map(row => row.id).filter(Boolean)
  if (!ids.length) return
  const result = await knowledgeApi.batchDelete(ids) as any
  ElMessage.success(`已删除 ${result.deleted_count || 0} 条`)
  selectedRows.value = []
  loadFAQs()
  loadStats()
}

async function handleDeleteSource(sourceFile: string) {
  const result = await knowledgeApi.removeBySource(sourceFile) as any
  ElMessage.success(`已删除来源文件 ${sourceFile} 的 ${result.deleted_count || 0} 条`)
  loadFAQs()
  loadStats()
}

function handleImport() {
  fileInput.value?.click()
}

async function onFileSelect(event: Event) {
  const target = event.target as HTMLInputElement
  const file = target.files?.[0]
  if (file) {
    await knowledgeApi.upload(file)
    ElMessage.success(`导入成功：${file.name}`)
    loadFAQs()
    loadStats()
  }
  target.value = ''
}

async function testSearch() {
  if (!searchQuery.value.trim()) {
    ElMessage.warning('请输入检索问题')
    return
  }
  const result = await knowledgeApi.search(searchQuery.value, 5) as any
  searchResults.value = result.results || []
}

function getScoreColor(score: number): string {
  if (score >= 0.8) return '#67c23a'
  if (score >= 0.6) return '#e6a23c'
  return '#f56c6c'
}

loadFAQs()
loadStats()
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
.stats-bar {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}
.search-test {
  margin-top: 30px;
  padding-top: 20px;
  border-top: 1px solid #eee;
}
</style>
