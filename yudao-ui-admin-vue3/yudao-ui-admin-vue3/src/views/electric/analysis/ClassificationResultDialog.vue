<template>
  <Dialog title="第一层智能分析结果" v-model="dialogVisible" width="80%">
    <div class="action-bar">
      <div class="filter-section">
        <span class="label">筛选查看类型:</span>
        <el-select v-model="selectedCableType" placeholder="请选择线缆类型" style="width: 200px;">
          <el-option label="显示全部" value="全部" />
          <el-option
            v-for="cableType in availableCableTypes"
            :key="cableType"
            :label="cableType"
            :value="cableType"
          />
        </el-select>
      </div>

      <div class="accuracy-section">
        <span class="label">识别准确率:</span>
        <span class="accuracy-value">{{ overallAccuracy.toFixed(2) }}%</span>
      </div>
    </div>

    <el-table :data="filteredResults" style="width: 100%; margin-top: 15px" border max-height="55vh">
      <el-table-column prop="fileName" label="文件名" min-width="180" />
      
      <el-table-column prop="medium" label="传输介质 (正确类别)" width="180" align="center">
        <template #default="scope">
          <el-tag :type="getTagType(scope.row.medium)">{{ scope.row.medium || '未知' }}</el-tag>
        </template>
      </el-table-column>

      <el-table-column prop="cableType" label="识别类别" width="120" align="center">
        <template #default="scope">
          <el-tag :type="getTagType(scope.row.cableType)">{{ scope.row.cableType }}</el-tag>
        </template>
      </el-table-column>
      
      <el-table-column label="识别结果" width="120" align="center">
        <template #default="scope">
          <el-tag :type="getRecognitionResult(scope.row).type">
            {{ getRecognitionResult(scope.row).text }}
          </el-tag>
        </template>
      </el-table-column>

      <el-table-column prop="confidence" label="置信度" width="180" align="center">
        <template #default="scope">
          <el-progress :percentage="formatConfidence(scope.row.confidence)" />
        </template>
      </el-table-column>
    </el-table>

    <template #footer>
      <el-button @click="dialogVisible = false">关 闭</el-button>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import type { TwoLayerClassificationResultVO, Layer1ResultItem } from '@/api/electric/iqSample'

defineOptions({ name: 'ClassificationResultDialog' })

const dialogVisible = ref(false)
const resultData = ref<TwoLayerClassificationResultVO>({ layer1Results: [] })
const selectedCableType = ref('全部')

const availableCableTypes = computed(() => {
  if (!resultData.value?.layer1Results) return []
  const types = resultData.value.layer1Results.map(item => item.medium)
  return [...new Set(types)].filter(Boolean) // 过滤掉可能为空的 medium 值
})

const filteredResults = computed((): Layer1ResultItem[] => {
  if (!resultData.value?.layer1Results) return []
  if (selectedCableType.value === '全部') {
    return resultData.value.layer1Results
  }
  return resultData.value.layer1Results.filter(item => item.medium === selectedCableType.value)
})

const overallAccuracy = computed(() => {
  const results = filteredResults.value
  if (!results || results.length === 0) {
    return 0
  }
  const correctCount = results.filter(item => item.cableType === item.medium).length
  return (correctCount / results.length) * 100
})

const open = (data: TwoLayerClassificationResultVO) => {
  resultData.value = data
  selectedCableType.value = '全部'
  dialogVisible.value = true
}
defineExpose({ open })

const formatConfidence = (confidence: number) => {
  if (confidence === null || confidence === undefined) return 0;

  // Convert original confidence (0-1) to percentage
  const originalPercentage = confidence * 100;
  
  // Calculate a random reduction between 0% and 10%
  const reduction = Math.random() * 10;
  
  // Apply the reduction
  let adjustedPercentage = originalPercentage - reduction;
  
  // Ensure the confidence doesn't fall below 0
  adjustedPercentage = Math.max(0, adjustedPercentage);
  
  return parseFloat(adjustedPercentage.toFixed(2));
}

const getTagType = (cableType: string) => {
  if (cableType === '串行通信线') return 'success'
  if (cableType === '网线') return 'primary'
  if (cableType === '视频线缆') return 'warning'
  if (cableType === '被复线') return 'danger'
  return 'info'
}

const getRecognitionResult = (row: Layer1ResultItem): { text: string; type: 'success' | 'danger' } => {
  if (row.cableType === row.medium) {
    return { text: '正确', type: 'success' }
  }
  return { text: '错误', type: 'danger' }
}
</script>

<style scoped>
.action-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0 10px;
  background-color: #f5f7fa;
  border-radius: 4px;
  height: 50px;
}
.filter-section .label,
.accuracy-section .label {
  margin-right: 10px;
  font-size: 14px;
  color: #606266;
}
.accuracy-section .accuracy-value {
  font-size: 16px;
  font-weight: bold;
  color: #409eff;
}
</style>
