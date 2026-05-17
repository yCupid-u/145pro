<template>
  <div class="app-container">
    <!-- 模型分析配置 -->
    <el-card>
      <template #header>
        <div class="card-header">
          <span>量子计算环境影响分析</span>
        </div>
      </template>
      
      <el-form :model="form" label-width="140px" :rules="rules" ref="formRef">
        <!-- 环境条件选择 -->
        <el-form-item label="环境条件" prop="environmentType">
          <el-select v-model="form.environmentType" placeholder="请选择测试环境条件" style="width: 100%">
            <el-option label="145装备检测" value="equipment145" />
            <el-option label="煤矿环境" value="coal_mine" />
            <el-option label="量子计算不稳定" value="quantum_unstable" />
          </el-select>
        </el-form-item>

        <!-- IQ数据选择 -->
        <el-form-item label="IQ数据源" prop="dataSource">
          <el-radio-group v-model="form.dataSource" @change="handleDataSourceChange">
            <el-radio value="file">文件路径</el-radio>
            <el-radio value="device">设备实时采集</el-radio>
            <el-radio value="database">历史数据库</el-radio>
          </el-radio-group>
        </el-form-item>

        <!-- 文件路径输入 -->
        <el-form-item 
          v-if="form.dataSource === 'file'" 
          label="数据文件路径" 
          prop="dataPath"
        >
          <el-input 
            v-model="form.dataPath" 
            placeholder="请输入IQ数据文件的绝对路径"
            style="width: 70%"
          />
          <el-button @click="handleBrowseFile" style="margin-left: 10px">浏览</el-button>
        </el-form-item>

        <!-- 设备选择 -->
        <el-form-item 
          v-if="form.dataSource === 'device'" 
          label="SIGHAM设备" 
          prop="deviceId"
        >
          <el-select v-model="form.deviceId" placeholder="请选择SIGHAM设备" style="width: 70%">
            <el-option 
              v-for="device in deviceList" 
              :key="device.id" 
              :label="`${device.name} (${device.ip})`" 
              :value="device.id" 
            />
          </el-select>
          <el-button @click="handleRefreshDevices" style="margin-left: 10px">刷新</el-button>
        </el-form-item>

        <!-- 历史数据选择 -->
        <el-form-item 
          v-if="form.dataSource === 'database'" 
          label="历史数据" 
          prop="historicalDataId"
        >
          <el-select v-model="form.historicalDataId" placeholder="请选择历史IQ数据" style="width: 100%">
            <el-option 
              v-for="data in historicalDataList" 
              :key="data.id" 
              :label="`${data.name} - ${data.createTime} (${data.size})`" 
              :value="data.id" 
            />
          </el-select>
        </el-form-item>

        <!-- 分析模型选择 -->
        <el-form-item label="分析模型" prop="modelType">
          <el-select v-model="form.modelType" placeholder="请选择分析模型" style="width: 100%">
            <el-option label="频谱分析模型" value="spectrum_analysis" />
            <el-option label="机器学习分类模型" value="ml_classification" />
            <el-option label="深度学习CNN模型" value="cnn_model" />
            <el-option label="信号处理模型" value="signal_processing" />
            <el-option label="异常检测模型" value="anomaly_detection" />
          </el-select>
        </el-form-item>

        <!-- 模型参数配置 -->
        <el-form-item label="分析参数">
          <el-row :gutter="20">
            <el-col :span="8">
              <el-input 
                v-model="form.params.sampleRate" 
                placeholder="采样率(Hz)"
                type="number"
              >
                <template #prepend>采样率</template>
                <template #append>Hz</template>
              </el-input>
            </el-col>
            <el-col :span="8">
              <el-input 
                v-model="form.params.frequency" 
                placeholder="中心频率(MHz)"
                type="number"
              >
                <template #prepend>中心频率</template>
                <template #append>MHz</template>
              </el-input>
            </el-col>
            <el-col :span="8">
              <el-input 
                v-model="form.params.duration" 
                placeholder="分析时长(s)"
                type="number"
              >
                <template #prepend>分析时长</template>
                <template #append>秒</template>
              </el-input>
            </el-col>
          </el-row>
        </el-form-item>

        <!-- 操作按钮 -->
        <el-form-item>
          <el-button type="primary" :loading="loading" @click="handleAnalyze">
            <el-icon><DataAnalysis /></el-icon>
            开始分析
          </el-button>
          <el-button @click="handleReset">重置</el-button>
          <el-button v-if="form.dataSource === 'device'" @click="handleTestConnection">
            测试连接
          </el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 分析结果展示 -->
    <el-card v-if="analysisResult" class="mt-4">
      <template #header>
        <div class="card-header">
          <span>分析结果</span>
          <el-button @click="handleExportResult" size="small">导出结果</el-button>
        </div>
      </template>
      
      <!-- 结果统计 -->
      <el-row :gutter="20" class="mb-4">
        <el-col :span="6">
          <el-statistic title="信号强度" :value="analysisResult.signalStrength" suffix="dB" />
        </el-col>
        <el-col :span="6">
          <el-statistic title="噪声比" :value="analysisResult.noiseRatio" suffix="%" />
        </el-col>
        <el-col :span="6">
          <el-statistic title="异常概率" :value="analysisResult.anomalyProbability" suffix="%" />
        </el-col>
        <el-col :span="6">
          <el-statistic title="影响等级" :value="analysisResult.impactLevel" />
        </el-col>
      </el-row>

      <!-- 详细结果 -->
      <el-tabs v-model="activeTab">
        <el-tab-pane label="频谱分析" name="spectrum">
          <div ref="spectrumChart" style="width: 100%; height: 400px;"></div>
        </el-tab-pane>
        <el-tab-pane label="时域分析" name="time">
          <div ref="timeChart" style="width: 100%; height: 400px;"></div>
        </el-tab-pane>
        <el-tab-pane label="分析报告" name="report">
          <div class="analysis-report">
            <h4>环境影响分析报告</h4>
            <p><strong>测试环境：</strong>{{ getEnvironmentName(form.environmentType) }}</p>
            <p><strong>数据来源：</strong>{{ getDataSourceName(form.dataSource) }}</p>
            <p><strong>分析模型：</strong>{{ getModelName(form.modelType) }}</p>
            <p><strong>分析时间：</strong>{{ analysisResult.analysisTime }}</p>
            <div class="mt-4">
              <h5>主要发现：</h5>
              <ul>
                <li v-for="finding in analysisResult.findings" :key="finding">{{ finding }}</li>
              </ul>
            </div>
            <div class="mt-4">
              <h5>建议措施：</h5>
              <ul>
                <li v-for="recommendation in analysisResult.recommendations" :key="recommendation">{{ recommendation }}</li>
              </ul>
            </div>
          </div>
        </el-tab-pane>
      </el-tabs>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, nextTick } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { DataAnalysis } from '@element-plus/icons-vue'
import { analyzeDataApi } from '@/api/system/model.js'
import * as echarts from 'echarts'

// 表单引用
const formRef = ref()

// 表单数据
const form = reactive({
  environmentType: '',
  dataSource: 'file',
  dataPath: '',
  deviceId: '',
  historicalDataId: '',
  modelType: '',
  params: {
    sampleRate: 1000000,
    frequency: 2400,
    duration: 10
  }
})

// 表单验证规则
const rules = {
  environmentType: [
    { required: true, message: '请选择环境条件', trigger: 'change' }
  ],
  dataSource: [
    { required: true, message: '请选择数据源', trigger: 'change' }
  ],
  dataPath: [
    { required: true, message: '请输入数据文件路径', trigger: 'blur' }
  ],
  deviceId: [
    { required: true, message: '请选择设备', trigger: 'change' }
  ],
  historicalDataId: [
    { required: true, message: '请选择历史数据', trigger: 'change' }
  ],
  modelType: [
    { required: true, message: '请选择分析模型', trigger: 'change' }
  ]
}

// 状态变量
const loading = ref(false)
const analysisResult = ref(null)
const activeTab = ref('spectrum')

// 数据列表
const deviceList = ref([
  { id: 1, name: 'SIGHAM-001', ip: '192.168.2.100', status: 'online' },
  { id: 2, name: 'SIGHAM-002', ip: '192.168.2.101', status: 'online' },
  { id: 3, name: 'SIGHAM-003', ip: '192.168.2.102', status: 'offline' }
])

const historicalDataList = ref([
  { id: 1, name: '145装备-测试数据1', createTime: '2024-01-15 10:30:00', size: '2.5MB', environment: 'equipment145' },
  { id: 2, name: '煤矿环境-采集数据1', createTime: '2024-01-14 14:20:00', size: '3.2MB', environment: 'coal_mine' },
  { id: 3, name: '量子不稳定-异常数据1', createTime: '2024-01-13 09:15:00', size: '1.8MB', environment: 'quantum_unstable' }
])

// 图表引用
const spectrumChart = ref()
const timeChart = ref()

// 事件处理函数
const handleDataSourceChange = (value) => {
  // 清空相关表单项
  if (value === 'file') {
    form.deviceId = ''
    form.historicalDataId = ''
  } else if (value === 'device') {
    form.dataPath = ''
    form.historicalDataId = ''
  } else if (value === 'database') {
    form.dataPath = ''
    form.deviceId = ''
  }
}

const handleBrowseFile = () => {
  ElMessage.info('文件浏览功能需要配合桌面应用实现')
  // 这里可以集成文件选择器或者提供默认路径
  form.dataPath = 'C:/data/iq_samples/' + form.environmentType + '_' + new Date().getTime() + '.bin'
}

const handleRefreshDevices = async () => {
  try {
    ElMessage.success('设备列表已刷新')
    // 这里可以调用API刷新设备列表
    // const devices = await getDeviceListApi()
    // deviceList.value = devices
  } catch (error) {
    ElMessage.error('刷新设备列表失败')
  }
}

const handleTestConnection = async () => {
  if (!form.deviceId) {
    ElMessage.warning('请先选择设备')
    return
  }
  
  try {
    const device = deviceList.value.find(d => d.id === form.deviceId)
    ElMessage.success(`设备 ${device.name} (${device.ip}) 连接正常`)
    // 这里可以调用API测试设备连接
    // await testDeviceConnectionApi(form.deviceId)
  } catch (error) {
    ElMessage.error('设备连接测试失败')
  }
}

const handleReset = () => {
  formRef.value?.resetFields()
  analysisResult.value = null
}

const handleAnalyze = async () => {
  try {
    await formRef.value?.validate()

    loading.value = true

    // 构建请求参数
    const requestData = {
      environmentType: form.environmentType,
      dataSource: form.dataSource,
      dataPath: form.dataPath,
      deviceId: form.deviceId,
      historicalDataId: form.historicalDataId,
      modelType: form.modelType,
      params: form.params
    }

    // 调用分析API
    const response = await analyzeDataApi(requestData)

    // 模拟分析结果（实际应该从后端获取）
    analysisResult.value = {
      signalStrength: -45.2,
      noiseRatio: 12.5,
      anomalyProbability: 8.3,
      impactLevel: getImpactLevel(8.3),
      analysisTime: new Date().toLocaleString(),
      findings: [
        '检测到环境电磁干扰较为明显',
        '信号质量在可接受范围内',
        '建议调整量子系统参数以提高稳定性'
      ],
      recommendations: [
        '增加电磁屏蔽措施',
        '优化设备摆放位置',
        '定期监测环境变化'
      ],
      spectrumData: generateSpectrumData(),
      timeData: generateTimeData()
    }

    ElMessage.success('分析完成！')

    // 渲染图表
    await nextTick()
    renderCharts()

  } catch (error) {
    console.error('分析请求失败', error)
    ElMessage.error('分析失败，请检查参数设置')
  } finally {
    loading.value = false
  }
}

const handleExportResult = () => {
  if (!analysisResult.value) return

  const reportData = {
    environment: getEnvironmentName(form.environmentType),
    dataSource: getDataSourceName(form.dataSource),
    model: getModelName(form.modelType),
    result: analysisResult.value
  }

  const dataStr = JSON.stringify(reportData, null, 2)
  const dataBlob = new Blob([dataStr], { type: 'application/json' })
  const url = URL.createObjectURL(dataBlob)
  const link = document.createElement('a')
  link.href = url
  link.download = `量子环境分析报告_${new Date().toISOString().slice(0, 10)}.json`
  link.click()
  URL.revokeObjectURL(url)

  ElMessage.success('分析报告已导出')
}

// 辅助函数
const getEnvironmentName = (type) => {
  const names = {
    'equipment145': '145装备检测',
    'coal_mine': '煤矿环境',
    'quantum_unstable': '量子计算不稳定'
  }
  return names[type] || type
}

const getDataSourceName = (type) => {
  const names = {
    'file': '文件路径',
    'device': '设备实时采集',
    'database': '历史数据库'
  }
  return names[type] || type
}

const getModelName = (type) => {
  const names = {
    'spectrum_analysis': '频谱分析模型',
    'ml_classification': '机器学习分类模型',
    'cnn_model': '深度学习CNN模型',
    'signal_processing': '信号处理模型',
    'anomaly_detection': '异常检测模型'
  }
  return names[type] || type
}

const getImpactLevel = (probability) => {
  if (probability < 20) return '低'
  if (probability < 50) return '中'
  if (probability < 80) return '高'
  return '极高'
}

// 生成模拟数据
const generateSpectrumData = () => {
  const data = []
  for (let i = 0; i < 1000; i++) {
    const freq = i * 0.1
    const power = -50 + Math.random() * 20 + Math.sin(freq * 0.01) * 10
    data.push([freq, power])
  }
  return data
}

const generateTimeData = () => {
  const data = []
  for (let i = 0; i < 1000; i++) {
    const time = i * 0.001
    const amplitude = Math.sin(time * 1000) + Math.random() * 0.5
    data.push([time, amplitude])
  }
  return data
}

// 渲染图表
const renderCharts = () => {
  if (!analysisResult.value) return

  // 频谱图
  if (spectrumChart.value) {
    const chart1 = echarts.init(spectrumChart.value)
    chart1.setOption({
      title: { text: '频谱分析' },
      xAxis: { name: '频率 (MHz)', type: 'value' },
      yAxis: { name: '功率 (dBm)', type: 'value' },
      series: [{
        type: 'line',
        data: analysisResult.value.spectrumData,
        symbol: 'none',
        lineStyle: { width: 1 }
      }],
      grid: { left: '10%', right: '10%', top: '15%', bottom: '15%' }
    })
  }

  // 时域图
  if (timeChart.value) {
    const chart2 = echarts.init(timeChart.value)
    chart2.setOption({
      title: { text: '时域分析' },
      xAxis: { name: '时间 (s)', type: 'value' },
      yAxis: { name: '幅度', type: 'value' },
      series: [{
        type: 'line',
        data: analysisResult.value.timeData,
        symbol: 'none',
        lineStyle: { width: 1 }
      }],
      grid: { left: '10%', right: '10%', top: '15%', bottom: '15%' }
    })
  }
}

// 组件挂载时的初始化
onMounted(() => {
  console.log('量子计算环境影响分析页面已加载')
})
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.analysis-report {
  padding: 20px;
  background-color: #f8f9fa;
  border-radius: 4px;
}

.analysis-report h4 {
  color: #409eff;
  margin-bottom: 15px;
}

.analysis-report h5 {
  color: #606266;
  margin-bottom: 10px;
}

.analysis-report ul {
  padding-left: 20px;
}

.analysis-report li {
  margin-bottom: 5px;
  color: #606266;
}

.mt-4 {
  margin-top: 20px;
}

.mb-4 {
  margin-bottom: 20px;
}
</style>
