<template>
  <Dialog title="第二层智能分析" v-model="dialogVisible" width="80%">
    <!-- 线缆类型选择区域 -->
    <div class="cable-type-section">
      <h3 class="section-title">选择线缆类型进行第二层分析</h3>
      <div class="cable-type-grid">
        <el-card 
          v-for="cableType in availableCableTypes" 
          :key="cableType.value"
          :class="['cable-card', { 'selected': selectedCableType === cableType.value }]"
          @click="selectCableType(cableType.value)"
          shadow="hover"
        >
          <div class="cable-card-content">
            <Icon :icon="cableType.icon" class="cable-icon" />
            <div class="cable-info">
              <div class="cable-name">{{ cableType.label }}</div>
              <div class="cable-count">{{ cableType.count }} 个样本</div>
            </div>
          </div>
        </el-card>
      </div>
    </div>

    <!-- 第二层分析操作区域 -->
    <div v-if="selectedCableType" class="analysis-section">
      <div class="analysis-header">
        <h3 class="section-title">{{ selectedCableType }} - 第二层分析</h3>
        <el-button 
          type="primary" 
          @click="performLayer2Analysis"
          :loading="layer2Loading"
          :disabled="getFilteredSamples().length === 0"
        >
          <Icon icon="ant-design:robot-filled" class="mr-5px" />
          开始第二层分析
        </el-button>
      </div>
      
      <!-- 显示将要分析的样本 -->
      <el-table :data="getFilteredSamples()" style="width: 100%; margin-top: 15px" border max-height="30vh">
        <el-table-column prop="fileName" label="文件名" min-width="200" />
        <el-table-column prop="medium" label="线缆类型" width="120" align="center">
          <template #default="scope">
            <el-tag :type="getTagType(scope.row.medium)">{{ scope.row.medium }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="sampleRate" label="采样率(Hz)" width="120" align="center" />
        <el-table-column prop="centerFrequency" label="中心频率(Hz)" width="140" align="center" />
        <el-table-column prop="bandwidth" label="带宽(Hz)" width="120" align="center" />
      </el-table>
    </div>

    <!-- 第二层分析结果显示区域 -->
    <div v-if="layer2Result" class="result-section">
      <h3 class="section-title">第二层分析结果</h3>
      <div class="result-content">
        <div v-if="layer2Result.message" class="result-message">
          <el-alert :title="layer2Result.message" type="info" show-icon />
        </div>
        <div v-if="layer2Result.svgUrl" class="result-svg">
          <img :src="layer2Result.svgUrl" alt="分析结果图表" class="result-image" />
        </div>
      </div>
    </div>

    <template #footer>
      <el-button @click="dialogVisible = false">关 闭</el-button>
      <el-button v-if="layer2Result" type="success" @click="downloadResult">
        <Icon icon="ep:download" class="mr-5px" />
        下载结果
      </el-button>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import type { Layer2ResultVO, IqSampleVO } from '@/api/electric/iqSample'
import { IqSampleApi } from '@/api/electric/iqSample'
import { getDictOptions } from '@/utils/dict'

defineOptions({ name: 'Layer2ClassificationDialog' })

const message = useMessage()

const dialogVisible = ref(false)
const selectedCableType = ref('')
const layer2Loading = ref(false)
const layer2Result = ref<Layer2ResultVO | null>(null)
const availableSamples = ref<IqSampleVO[]>([])
const loading = ref(false)

// 获取线缆类型字典数据
const mediumDict = ref(getDictOptions('medium_type'))

// 线缆类型配置
const cableTypeConfig = {
  '串行通信线': {
    label: '串行通信线',
    icon: 'mdi:cable-data',
    apiMethod: 'classifyBaudRateBatch',
    description: '波特率分析'
  },
  '网线': {
    label: '网线',
    icon: 'mdi:ethernet-cable',
    apiMethod: 'classifyNetworkProtocolBatch',
    description: '网络协议分析'
  },
  'VGA': {
    label: '视频线缆',
    icon: 'mdi:monitor',
    apiMethod: 'classifyVgaBatch',
    description: 'VGA信号分析'
  },
  '被复线': {
    label: '被复线',
    icon: 'mdi:cable',
    apiMethod: 'classifyTwistedPairBatch',
    description: '被复线分析'
  }
}

// 计算可用的线缆类型
const availableCableTypes = computed(() => {
  if (!availableSamples.value.length) return []
  
  const typeCount = new Map<string, number>()
  availableSamples.value.forEach(item => {
    if (item.medium) {
      const count = typeCount.get(item.medium) || 0
      typeCount.set(item.medium, count + 1)
    }
  })
  
  return Array.from(typeCount.entries())
    .filter(([medium]) => {
      // 检查是否有对应的线缆类型配置
      const dictItem = mediumDict.value.find(dict => dict.label === medium)
      return dictItem && cableTypeConfig[medium]
    })
    .map(([medium, count]) => ({
      value: medium,
      label: medium,
      icon: cableTypeConfig[medium]?.icon || 'mdi:cable',
      count
    }))
})

// 获取筛选后的样本
const getFilteredSamples = () => {
  if (!selectedCableType.value || !availableSamples.value.length) return []
  return availableSamples.value.filter(item => item.medium === selectedCableType.value)
}

// 选择线缆类型
const selectCableType = (cableType: string) => {
  selectedCableType.value = cableType
  layer2Result.value = null // 清除之前的结果
}

// 执行第二层分析
const performLayer2Analysis = async () => {
  const filteredSamples = getFilteredSamples()
  if (filteredSamples.length === 0) {
    message.warning('没有可分析的样本')
    return
  }

  try {
    await message.confirm(`确定要对 ${filteredSamples.length} 个${selectedCableType.value}样本进行第二层分析吗？`)
    
    layer2Loading.value = true
    const sampleIds = filteredSamples.map(item => item.id)
    const apiMethod = cableTypeConfig[selectedCableType.value]?.apiMethod
    
    if (!apiMethod) {
      throw new Error(`不支持的线缆类型: ${selectedCableType.value}`)
    }
    
    // 根据线缆类型调用对应的API
    let result: Layer2ResultVO
    switch (apiMethod) {
      case 'classifyBaudRateBatch':
        result = await IqSampleApi.classifyBaudRateBatch(sampleIds)
        break
      case 'classifyNetworkProtocolBatch':
        result = await IqSampleApi.classifyNetworkProtocolBatch(sampleIds)
        break
      case 'classifyVgaBatch':
        result = await IqSampleApi.classifyVgaBatch(sampleIds)
        break
      case 'classifyTwistedPairBatch':
        result = await IqSampleApi.classifyTwistedPairBatch(sampleIds)
        break
      default:
        throw new Error(`未支持的分析类型: ${apiMethod}`)
    }
    
    layer2Result.value = result
    message.success('第二层分析完成！')
    
  } catch (e) {
    console.error('第二层分析失败', e)
    message.error('第二层分析失败，请查看控制台日志')
  } finally {
    layer2Loading.value = false
  }
}

// 加载IQ样本数据
const loadIqSamples = async () => {
  loading.value = true
  try {
    const data = await IqSampleApi.getIqSamplePage({ 
      pageNo: 1, 
      pageSize: 1000 // 获取更多数据，或者可以分页处理
    })
    availableSamples.value = data.list || []
  } catch (e) {
    console.error('加载IQ样本失败', e)
    message.error('加载IQ样本失败')
  } finally {
    loading.value = false
  }
}

// 打开对话框
const open = () => {
  selectedCableType.value = ''
  layer2Result.value = null
  dialogVisible.value = true
  loadIqSamples() // 打开对话框时加载数据
}

// 下载结果
const downloadResult = () => {
  if (layer2Result.value?.svgUrl) {
    const link = document.createElement('a')
    link.href = layer2Result.value.svgUrl
    link.download = `${selectedCableType.value}_分析结果.svg`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
  }
}

// 工具函数
const getTagType = (cableType: string) => {
  if (cableType === '串行通信线') return 'success'
  if (cableType === '网线') return 'primary'
  if (cableType === 'VGA' || cableType === '视频线缆') return 'warning'
  if (cableType === '被复线') return 'danger'
  return 'info'
}

defineExpose({ open })
</script>

<style scoped>
.section-title {
  font-size: 16px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 16px;
  border-left: 4px solid #409eff;
  padding-left: 12px;
}

.cable-type-section {
  margin-bottom: 24px;
}

.cable-type-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 16px;
}

.cable-card {
  cursor: pointer;
  transition: all 0.3s ease;
  border: 2px solid transparent;
}

.cable-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
}

.cable-card.selected {
  border-color: #409eff;
  background-color: #f0f8ff;
}

.cable-card-content {
  display: flex;
  align-items: center;
  gap: 12px;
}

.cable-icon {
  font-size: 32px;
  color: #409eff;
}

.cable-info {
  flex: 1;
}

.cable-name {
  font-size: 16px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 4px;
}

.cable-count {
  font-size: 14px;
  color: #909399;
}

.analysis-section {
  margin-bottom: 24px;
  padding: 16px;
  background-color: #f5f7fa;
  border-radius: 8px;
}

.analysis-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.result-section {
  margin-top: 24px;
  padding: 16px;
  background-color: #f9f9f9;
  border-radius: 8px;
}

.result-content {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.result-message {
  margin-bottom: 16px;
}

.result-svg {
  text-align: center;
}

.result-image {
  max-width: 100%;
  max-height: 500px;
  border: 1px solid #dcdfe6;
  border-radius: 4px;
  background-color: white;
}
</style>
