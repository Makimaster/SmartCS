<template>
  <div class="settings-page">
    <div class="page-header">
      <h3>系统配置</h3>
      <el-button type="primary" @click="saveSettings">保存配置</el-button>
    </div>

    <el-alert
      class="settings-alert"
      type="warning"
      show-icon
      :closable="false"
      title="当前配置保存为后端进程内状态，服务重启后恢复默认；企业级版本应接入数据库或配置中心并标注生效范围。"
    />

    <el-card title="模型参数" class="config-card">
      <el-form :model="form" label-width="150px">
        <el-form-item label="Temperature（温度）">
          <div class="slider-row">
            <el-slider v-model="form.temperature" :min="0" :max="2" :step="0.1" />
            <span class="slider-value">{{ form.temperature.toFixed(1) }}</span>
          </div>
          <span class="form-tip">控制输出的随机性，值越高越随机，越低越确定</span>
        </el-form-item>

        <el-form-item label="Top-P（核采样）">
          <div class="slider-row">
            <el-slider v-model="form.top_p" :min="0" :max="1" :step="0.05" />
            <span class="slider-value">{{ form.top_p.toFixed(2) }}</span>
          </div>
          <span class="form-tip">控制采样的范围，较小的值会使模型更关注高概率的词</span>
        </el-form-item>

        <el-form-item label="Max Tokens（最大长度）">
          <div class="slider-row">
            <el-slider v-model="form.max_tokens" :min="256" :max="8192" :step="256" />
            <span class="slider-value">{{ form.max_tokens }}</span>
          </div>
          <span class="form-tip">限制生成文本的最大长度，影响响应速度和质量</span>
        </el-form-item>
      </el-form>
    </el-card>

    <el-card title="转人工阈值配置" class="config-card">
      <el-form :model="form" label-width="150px">
        <el-form-item label="情感阈值">
          <div class="slider-row">
            <el-slider v-model="form.escalate_threshold" :min="1" :max="5" :step="1" />
            <span class="slider-value">{{ form.escalate_threshold }}分</span>
          </div>
          <span class="form-tip">当用户情感分低于此值时自动转人工（1=极度不满，5=非常满意）</span>
        </el-form-item>
      </el-form>
    </el-card>

    <el-card title="推荐配置" class="config-card">
      <el-form :model="form" label-width="150px">
        <el-form-item label="热门推荐数量">
          <div class="slider-row">
            <el-slider v-model="form.recommend_count" :min="5" :max="20" :step="1" />
            <span class="slider-value">{{ form.recommend_count }}个</span>
          </div>
          <span class="form-tip">每次推荐返回的商品数量</span>
        </el-form-item>
      </el-form>
    </el-card>

    <el-card title="配置说明" class="config-card">
      <h4>模型参数说明：</h4>
      <ul>
        <li><strong>Temperature</strong>：建议值 0.5-1.0，客服场景推荐 0.7</li>
        <li><strong>Top-P</strong>：建议值 0.8-0.95，与 Temperature 配合使用</li>
        <li><strong>Max Tokens</strong>：建议值 1024-4096，根据对话复杂度调整</li>
      </ul>
      <h4 style="margin-top: 15px">转人工策略：</h4>
      <ul>
        <li>连续 2 轮情感分 ≤ 阈值 → 自动转人工</li>
        <li>用户明确说"转人工" → 立即转接</li>
        <li>Agent 3 轮无解 → 建议转人工</li>
      </ul>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus/es/components/message/index.mjs'
import { settingsApi, type SystemSettings } from '@/api/settings'

const form = ref<SystemSettings>({
  temperature: 0.7,
  top_p: 0.9,
  max_tokens: 2048,
  escalate_threshold: 2,
  recommend_count: 10,
})

onMounted(async () => {
  const settings = await settingsApi.get()
  form.value = { ...settings }
})

async function saveSettings() {
  await settingsApi.update(form.value)
  ElMessage.success('配置已保存')
}
</script>

<style scoped>
.settings-page {
  padding: 20px;
}
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}
.settings-alert {
  margin-bottom: 20px;
}
.config-card {
  margin-bottom: 20px;
}
.slider-row {
  display: flex;
  align-items: center;
  gap: 15px;
}
.slider-value {
  width: 60px;
  text-align: right;
  font-weight: 600;
  color: #409eff;
}
.form-tip {
  font-size: 12px;
  color: #909399;
}
</style>
