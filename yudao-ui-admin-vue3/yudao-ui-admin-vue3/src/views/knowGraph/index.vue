

// =================================================================================
// 文件 2: src/views/electric/kg/index.vue (Vue 页面文件)
// 作用: 实现用户交互的前端页面
// =================================================================================

<template>
  <div class="p-4">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>知识图谱智能分析</span>
          <el-button type="info" size="small" class="ml-2" @click="openNeo4jBrowser">
            <Icon icon="ep:link" class="mr-1" />
            打开知识图谱数据库
          </el-button>
        </div>
      </template>

      <el-tabs v-model="activeTab">
        <!-- 信号分析 Tab -->
        <el-tab-pane label="信号分析" name="signal">
          <el-form :model="signalForm" label-width="120px" :disabled="loading">
            <el-form-item label="选择泄漏源">
              <el-select
                v-model="signalForm.selectedSource"
                placeholder="请选择要分析的泄漏源"
                class="w-full"
                filterable
              >
                <el-option
                  v-for="item in sourceOptions"
                  :key="item"
                  :label="item"
                  :value="item"
                />
              </el-select>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="handleSignalAnalyze" :loading="loading">
                <Icon icon="ep:search" class="mr-2" />
                开始分析
              </el-button>
            </el-form-item>
          </el-form>
        </el-tab-pane>

        <!-- 文本问答 Tab -->
        <el-tab-pane label="文本问答" name="text">
          <el-form :model="textForm" label-width="120px" :disabled="loading">
            <el-form-item label="输入问题">
              <el-input
                v-model="textForm.question"
                type="textarea"
                :rows="4"
                placeholder="请输入您想咨询的领域问题，例如：网线和电源线如何进行电磁泄漏源信号采集？"
              />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="handleTextAnalyze" :loading="loading">
                <Icon icon="ep:search" class="mr-2" />
                提交问题
              </el-button>
            </el-form-item>
          </el-form>
        </el-tab-pane>
      </el-tabs>

      <!-- 结果展示区域 -->
      <el-divider />
      <div class="result-wrapper">
        <h3 class="font-bold mb-2">分析结果:</h3>
        <el-input
          v-model="analysisResult"
          type="textarea"
          :rows="15"
          placeholder="此处显示分析结果..."
          readonly
          v-loading="loading"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { getKgSources, fileAnalyzeKgSource, textAnalyzeKgSource } from '@/api/electric/kg'

// --- 响应式状态定义 ---
const loading = ref(false)
const activeTab = ref('signal') // 当前激活的 Tab
const sourceOptions = ref<string[]>([]) // 泄漏源下拉选项
const analysisResult = ref('') // 分析结果文本

// 信号分析表单
const signalForm = ref({
  selectedSource: ''
})

// 文本问答表单
const textForm = ref({
  question: ''
})

// --- 生命周期函数 ---
onMounted(() => {
  fetchSources()
})

// --- API 调用函数 ---

// 获取所有泄漏源
const fetchSources = async () => {
  loading.value = true
  try {
    sourceOptions.value = await getKgSources()
  } catch (error) {
    ElMessage.error('获取泄漏源列表失败')
    console.error(error)
  } finally {
    loading.value = false
  }
}

// 处理信号分析
const handleSignalAnalyze = async () => {
  if (!signalForm.value.selectedSource) {
    ElMessage.warning('请先选择一个泄漏源')
    return
  }
  loading.value = true
  analysisResult.value = '正在分析中，请稍候...'
  try {
    const data = await fileAnalyzeKgSource({ source_name: signalForm.value.selectedSource })
    // 在结果中包含用户选择的泄漏源
    analysisResult.value = `【分析目标】: ${signalForm.value.selectedSource}\n\n${data}`
  } catch (error) {
    analysisResult.value = `【分析目标】: ${signalForm.value.selectedSource}\n\n分析失败，请查看后台日志。错误信息: ${error}`
    ElMessage.error('信号分析失败')
    console.error(error)
  } finally {
    loading.value = false
  }
}

// 处理文本问答
const handleTextAnalyze = async () => {
  if (!textForm.value.question.trim()) {
    ElMessage.warning('请输入您的问题')
    return
  }
  loading.value = true
  analysisResult.value = '正在分析中，请稍候...'
  try {
    const data = await textAnalyzeKgSource({ source_name: textForm.value.question })
    // 在结果中包含用户输入的问题
    analysisResult.value = `【用户问题】: ${textForm.value.question}\n\n${data}`
  } catch (error) {
    analysisResult.value = `【用户问题】: ${textForm.value.question}\n\n分析失败，请查看后台日志。错误信息: ${error}`
    ElMessage.error('文本问答失败')
    console.error(error)
  } finally {
    loading.value = false
  }
}

// 在新标签页打开 Neo4j 浏览器
const openNeo4jBrowser = () => {
  try {
    const url = 'http://localhost:7474/browser/'
    // 使用 window.open 在新标签页打开。如果弹窗被阻止，尝试使用 location.href 作为回退
    const newWindow = window.open(url, '_blank')
    if (!newWindow) {
      // 弹窗被浏览器阻止，使用当前窗口跳转
      window.location.href = url
    }
  } catch (err) {
    console.error('打开 Neo4j 浏览器失败:', err)
    ElMessage.error('无法打开 Neo4j 浏览器，请检查浏览器弹窗设置')
  }
}
</script>

<style scoped>
.card-header {
  font-size: 18px;
  font-weight: bold;
}
.result-wrapper {
  margin-top: 20px;
}
.w-full {
  width: 100%;
}
</style>
