<template>
  <div class="analysis-page">
    <el-row :gutter="20">
      <el-col :span="16">
        <el-card class="selection-card mb-4" shadow="never">
          <template #header>
            <div class="card-header">
              <div class="header-left">
                <Icon icon="ep:data-line" class="mr-5px" />
                <span>信号选择与分析</span>
              </div>
              <div class="header-right">
                <el-tag v-if="!recordDetails" type="warning" size="small">
                  <Icon icon="ep:warning" class="mr-5px" />
                  请选择一条记录开始分析
                </el-tag>
                <el-tag v-else type="success" size="small">
                  <Icon icon="ep:check" class="mr-5px" />
                  已选择: {{ recordDetails.fileName }}
                </el-tag>
              </div>
            </div>
          </template>
          <el-form
            ref="queryFormRef"
            :model="searchParams"
            :inline="true"
            label-width="110px"
            class="mb-4"
          >
            <el-form-item label="原始CSV文件名" prop="fileName">
              <el-input
                v-model="searchParams.fileName"
                placeholder="请输入原始CSV文件名"
                clearable
                @keyup.enter="handleSearch"
                style="width: 240px"
              />
            </el-form-item>
            <el-form-item label="信号类型" prop="signalType">
              <el-select
                v-model="searchParams.signalType"
                placeholder="请选择信号类型"
                clearable
                style="width: 240px"
                @change="handleSignalTypeChange"
              >
                <el-option
                  v-for="dict in filteredSignalTypeDict"
                  :key="dict.value"
                  :label="dict.label"
                  :value="dict.value"
                />
              </el-select>
            </el-form-item>
            <el-form-item label="传输介质" prop="medium">
              <el-select
                v-model="searchParams.medium"
                placeholder="请选择传输介质"
                clearable
                style="width: 240px"
                @change="handleMediumChange"
              >
                <el-option
                  v-for="dict in filteredMediumDict"
                  :key="dict.value"
                  :label="dict.label"
                  :value="dict.value"
                />
              </el-select>
            </el-form-item>
            <el-form-item label="采集时间" prop="createTime">
              <el-date-picker
                v-model="searchParams.createTime"
                value-format="YYYY-MM-DD HH:mm:ss"
                type="datetimerange"
                range-separator="至"
                start-placeholder="开始日期时间"
                end-placeholder="结束日期时间"
                :default-time="[new Date(0, 0, 0, 0, 0, 0), new Date(0, 0, 0, 23, 59, 59)]"
                class="!w-350px"
              />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="handleSearch">
                <Icon icon="ep:search" class="mr-5px" />
                搜索
              </el-button>
              <el-button @click="resetSearch">
                <Icon icon="ep:refresh" class="mr-5px" />
                重置
              </el-button>
            </el-form-item>
          </el-form>

          <div class="selection-hint">
            <el-alert title="操作说明" type="info" :closable="false" show-icon>
              <template #default>
                使用上方搜索框快速定位记录，点击下方表格中的任意一行选择要分析的数据记录。选中后可在下方进行特征提取分析。新采集的数据会自动刷新到此列表。
              </template>
            </el-alert>
          </div>
          <el-table
            v-loading="pageLoading"
            :data="filteredRecords"
            highlight-current-row
            @row-click="handleRecordSelectionChange"
            :row-class-name="tableRowClassName"
            height="300px"
            style="width: 100%"
            :empty-text="pageLoading ? '正在加载数据...' : '暂无数据'"
            stripe
            border
          >
            <el-table-column prop="id" label="ID" width="60" align="center">
              <template #default="scope">
                <el-tag
                  v-if="scope.row.id === selectedRecordId"
                  type="success"
                  size="small"
                  effect="dark"
                >
                  <Icon icon="ep:check" class="mr-1" />
                  {{ scope.row.id }}
                </el-tag>
                <span v-else>{{ scope.row.id }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="fileName" label="文件名" width="300" show-overflow-tooltip>
              <template #default="scope">
                <div class="file-name-cell">
                  <Icon icon="ep:document" class="mr-2 text-blue-500" />
                  <span :class="{ 'selected-text': scope.row.id === selectedRecordId }">
                    {{ scope.row.fileName }}
                  </span>
                </div>
              </template>
            </el-table-column>
            <el-table-column prop="signalType" label="信号类型" width="130" />
            <el-table-column prop="medium" label="传输介质" width="110" />
            <el-table-column prop="createTime" label="采集时间" width="150">
              <template #default="scope">
                {{ new Date(scope.row.createTime || scope.row.processedAt).toLocaleString('zh-CN') }}
              </template>
            </el-table-column>
          </el-table>
        </el-card>

        <el-card shadow="hover" class="analysis-card mb-4">
          <template #header>
            <div class="card-header">
              <Icon icon="ep:magic-stick" class="mr-5px" />
              <span>特征提取与可解释性分析</span>
              <el-button
                type="success"
                size="large"
                @click="runFeatureExtraction"
                :loading="featureExtractionLoading"
                :disabled="!recordDetails"
                class="ml-auto analysis-button"
              >
                <Icon v-if="!featureExtractionLoading" icon="ep:magic-stick" class="mr-5px" />
                {{ featureExtractionLoading ? '分析中...' : '执行分析' }}
              </el-button>
            </div>
          </template>
          <div v-loading="featureExtractionLoading" class="analysis-content">
            <div v-if="featureExtractionResult" class="feature-result">
              <div ref="featureChartRef" class="chart-container"></div>
            </div>
            <el-empty v-else description="请先选择记录并执行分析" />
          </div>
        </el-card>

        <el-card
          v-if="featureExtractionResult?.result?.metrics"
          shadow="never"
          class="metrics-card"
        >
          <template #header>
            <div class="card-header">
              <Icon icon="ep:data-analysis" class="mr-5px" />
              <span>性能指标对比</span>
            </div>
          </template>
          <el-descriptions :column="3" border size="large">
            <el-descriptions-item label="指标类型" label-align="center" align="center">
              <strong>处理前</strong>
            </el-descriptions-item>
            <el-descriptions-item label="指标类型" label-align="center" align="center">
              <strong>处理后</strong>
            </el-descriptions-item>
            <el-descriptions-item label="提升值" label-align="center" align="center">
              <strong>提升值</strong>
            </el-descriptions-item>

            <template v-for="(metricName, key) in metricNames" :key="key">
              <el-descriptions-item :label="metricName" label-align="center" align="center">
                <el-tag type="info" size="large">
                  {{ featureExtractionResult.result.metrics.before[key]?.toFixed(4) }}
                </el-tag>
              </el-descriptions-item>
              <el-descriptions-item :label="metricName" label-align="center" align="center">
                <el-tag type="primary" size="large">
                  {{ featureExtractionResult.result.metrics.after[key]?.toFixed(4) }}
                </el-tag>
              </el-descriptions-item>
              <el-descriptions-item :label="metricName" label-align="center" align="center">
                <el-tag
                  :type="
                    getChangeType(
                      featureExtractionResult.result.metrics.after[key],
                      featureExtractionResult.result.metrics.before[key],
                      key === 'mse'
                    )
                  "
                  size="large"
                  effect="dark"
                >
                  {{
                    getDeltaValue(
                      featureExtractionResult.result.metrics.after[key],
                      featureExtractionResult.result.metrics.before[key]
                    )
                  }}
                </el-tag>
              </el-descriptions-item>
            </template>
          </el-descriptions>
        </el-card>
      </el-col>

      <el-col :span="8">
        <el-card class="mb-4" shadow="never">
          <template #header>
            <div class="card-header">
              <div class="header-left">
                <Icon icon="ep:upload-filled" class="mr-5px" />
                <span>Rigol 示波器采集</span>
              </div>
            </div>
          </template>

          <div class="flex items-center mb-4">
            <el-form :inline="true" label-width="100px">
              <el-form-item label="设备 IP 地址" prop="ip">
                <el-input
                  v-model="rigolFormData.ip"
                  placeholder="TCPIP0::192.168.1.10::INSTR"
                  style="width: 250px"
                  :disabled="isDeviceConnected || connectLoading"
                />
              </el-form-item>
              <el-form-item label-width="0">
                <el-button
                  type="primary"
                  plain
                  @click="connectDevice"
                  :loading="connectLoading"
                  :disabled="isDeviceConnected"
                  >连接</el-button
                >
                <el-button type="warning" plain @click="disconnectDevice" :disabled="!isDeviceConnected"
                  >断开</el-button
                >
              </el-form-item>
            </el-form>
          </div>

          <el-form
            ref="rigolFormRef"
            :model="rigolFormData"
            :rules="rigolFormRules"
            label-width="100px"
          >
            <el-form-item label="文件名" prop="filename">
              <el-input v-model="rigolFormData.filename" placeholder="请输入文件名" />
            </el-form-item>
            <el-form-item label="传输介质" prop="medium">
              <el-select
                v-model="rigolFormData.medium"
                placeholder="请选择"
                class="w-full"
                @change="handleRigolMediumChange"
              >
                <el-option
                  v-for="dict in mediumDict"
                  :key="dict.value"
                  :label="dict.label"
                  :value="dict.value"
                />
              </el-select>
            </el-form-item>
            <el-form-item label="信号类型" prop="signalType">
              <el-select v-model="rigolFormData.signalType" placeholder="自动确定" class="w-full">
                <el-option
                  v-for="dict in signalTypeDict"
                  :key="dict.value"
                  :label="dict.label"
                  :value="dict.value"
                />
              </el-select>
            </el-form-item>
            <el-form-item label="信号特有字段" prop="signalParamValue">
              <el-select 
                v-model="rigolFormData.signalParamValue" 
                placeholder="请先选择传输介质" 
                class="w-full"
                clearable
              >
                <el-option
                  v-for="option in currentRigolSignalSpecialTypeOptions"
                  :key="option"
                  :label="option"
                  :value="option"
                />
              </el-select>
            </el-form-item>
            <el-form-item label="采集通道" prop="channel">
              <el-select v-model="rigolFormData.channel" multiple placeholder="请选择" class="w-full">
                <el-option label="Channel 1" :value="1" />
                <el-option label="Channel 2" :value="2" />
                <el-option label="Channel 3" :value="3" />
                <el-option label="Channel 4" :value="4" />
              </el-select>
            </el-form-item>
            <el-form-item label="采样率 (Hz)" prop="sampleRate">
              <el-input-number
                v-model="rigolFormData.sampleRate"
                placeholder="请输入"
                class="w-full"
                :min="1"
                :step="1000000"
              />
            </el-form-item>
            <el-form-item label="采集深度" prop="sampleDepth">
              <el-select v-model="rigolFormData.sampleDepth" placeholder="请选择" class="w-full">
                <el-option
                  v-for="item in rigolDepthOptions"
                  :key="item.value"
                  :label="item.label"
                  :value="item.value"
                />
              </el-select>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="submitRigolForm" class="w-full" size="large"
                >开始采集</el-button
              >
            </el-form-item>
          </el-form>
        </el-card>

        <el-card class="timer-card" shadow="never">
          <template #header>
            <div class="card-header">
              <div class="header-left">
                <Icon icon="ep:timer" class="mr-5px" />
                <span>计时器</span>
              </div>
            </div>
          </template>
          <el-row :gutter="20">
            <el-col :span="24" class="mb-4">
              <div class="countdown-section">
                <div class="countdown-header">
                  <Icon icon="ep:download" class="mr-5px" />
                  <span>采集计时</span>
                </div>
                <div class="countdown-display">
                  <el-tag
                    :type="isCollectTimerRunning ? 'primary' : 'info'"
                    size="large"
                    class="timer-display"
                    :class="{ 'active-timer': isCollectTimerRunning }"
                  >
                    {{ formatTimerTime(collectElapsedTime) }}
                  </el-tag>
                </div>
                <div class="countdown-controls">
                  <el-button
                    v-if="!isCollectTimerRunning"
                    type="primary"
                    size="small"
                    @click="startCollectTimer"
                    :icon="'ep:video-play'"
                    >开始</el-button
                  >
                  <el-button
                    v-else
                    type="warning"
                    size="small"
                    @click="stopCollectTimer"
                    :icon="'ep:video-pause'"
                    >停止</el-button
                  >
                  <el-button
                    @click="resetCollectTimer"
                    :icon="'ep:refresh'"
                    size="small"
                    :disabled="isCollectTimerRunning"
                    >重置</el-button
                  >
                </div>
              </div>
            </el-col>
            <el-col :span="24">
              <div class="countdown-section">
                <div class="countdown-header">
                  <Icon icon="ep:cpu" class="mr-5px" />
                  <span>特征提取计时</span>
                </div>
                <div class="countdown-display">
                  <el-tag
                    :type="isFeatureTimerRunning ? 'success' : 'info'"
                    size="large"
                    class="timer-display"
                    :class="{ 'active-timer': isFeatureTimerRunning }"
                  >
                    {{ formatTimerTime(featureElapsedTime) }}
                  </el-tag>
                </div>
                <div class="countdown-controls">
                  <el-button
                    v-if="!isFeatureTimerRunning"
                    type="success"
                    size="small"
                    @click="startFeatureTimer"
                    :icon="'ep:video-play'"
                    >开始</el-button
                  >
                  <el-button
                    v-else
                    type="warning"
                    size="small"
                    @click="stopFeatureTimer"
                    :icon="'ep:video-pause'"
                    >停止</el-button
                  >
                  <el-button
                    @click="resetFeatureTimer"
                    :icon="'ep:refresh'"
                    size="small"
                    :disabled="isFeatureTimerRunning"
                    >重置</el-button
                  >
                </div>
              </div>
            </el-col>
          </el-row>
        </el-card>
      </el-col>
    </el-row>

    <div v-if="isCapturing" class="fullscreen-loading">
      <div class="loading-content">
        <el-icon class="is-loading" :size="40"><Loading /></el-icon>
        <p class="loading-text">{{ captureStatusMessage }}</p>
        <p class="loading-subtext">这可能需要一些时间，具体取决于您的存储深度和采样率</p>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, nextTick, onBeforeUnmount, computed, reactive } from 'vue'
import { CsvRecordsApi, CsvRecordsVO, AnalysisApi } from '@/api/denoising/csvrecords'
import { useMessage } from '@/hooks/web/useMessage'
import * as echarts from 'echarts'
import { ElMessageBox, ElMessage } from 'element-plus'
import { Loading } from '@element-plus/icons-vue'
import {
  connectRigol,
  startRigolCapture,
  getRigolCaptureStatus,
  disconnectRigol,
  type RigolCaptureReq
} from '@/api/denoising/rigolCapture'
import { getDictOptions, DictDataType } from '@/utils/dict'

defineOptions({ name: 'DenoisingAnalysisWorkbench' })

const message = useMessage()

// ==================== 数据采集状态管理 (Rigol) ====================
const isCapturing = ref(false) // 控制全屏加载遮罩
const captureStatusMessage = ref('正在采集中，请稍候...') // 新增：用于显示遮罩中的消息
const isDeviceConnected = ref(false) // 设备连接状态
const rigolFormRef = ref()
const connectLoading = ref(false)
const rigolFormData = reactive<any>({
  ip: 'TCPIP0::192.168.1.10::INSTR',
  filename: 'Rigol_Capture_' + new Date().getTime(),
  signalType: undefined,
  medium: undefined,
  signalParamValue: '',
  channel: [1],
  sampleRate: 250e6,
  sampleDepth: '100k'
})
const rigolFormRules = reactive({
  ip: [{ required: true, message: 'IP地址不能为空', trigger: 'blur' }],
  filename: [{ required: true, message: '文件名不能为空', trigger: 'blur' }],
  signalType: [{ required: true, message: '信号类型不能为空', trigger: 'change' }],
  medium: [{ required: true, message: '传输介质不能为空', trigger: 'change' }],
  channel: [{ required: true, message: '至少选择一个通道', trigger: 'change' }],
  sampleRate: [{ required: true, message: '采样率不能为空', trigger: 'blur' }],
  sampleDepth: [{ required: true, message: '采集深度不能为空', trigger: 'change' }]
})

const rigolDepthOptions = ref([
  { label: '1k', value: '1k' },
  { label: '10k', value: '10k' },
  { label: '100k', value: '100k' },
  { label: '1M', value: '1M' },
  { label: '10M', value: '10M' },
  { label: '25M', value: '25M' },
  { label: '50M', value: '50M' },
  { label: '100M', value: '100M' },
  { label: '125M', value: '125M' }
])

// --- 新增：轮询状态 ---
let pollingInterval: NodeJS.Timeout | null = null

const stopPolling = () => {
  if (pollingInterval) {
    clearInterval(pollingInterval)
    pollingInterval = null
  }
}

// ==================== 分析页面状态管理 ====================

const mediumToModelTypeMap = {
  串行通信线: 'serial',
  网线: 'net',
  被复线: 'bfx',
  视频线缆: 'vga'
}

const pageLoading = ref(true)
const allRecords = ref<CsvRecordsVO[]>([])
const selectedRecordId = ref<number | null>(null)
const recordDetails = ref<CsvRecordsVO | null>(null)
const queryFormRef = ref() // 搜索表单的引用

// 搜索参数
const searchParams = reactive({
  fileName: undefined as string | undefined,
  signalType: undefined as string | undefined,
  medium: undefined as string | undefined,
  // 移除 signalSpecialType，因为它导致了表格不显示的问题
  // signalSpecialType: undefined as string | undefined,
  createTime: [] as any[]
})

// --- 字典和预设数据 ---
const mediumDict = ref<DictDataType[]>(getDictOptions('medium_type'))
const signalTypeDict = ref<DictDataType[]>(getDictOptions('electric_type'))
const signalSpecialTypeDict = ref<DictDataType[]>(getDictOptions('signal_special_type'))

// 传输介质预设配置
const mediumPresets = {
  '串行通信线': {
    signalType: '指令控制报文',
    signalSpecialType: ['波特率', '码元'],
    sampleRate: 3.125e6,

  },
  '网线': {
    signalType: '数据报文信号',
    signalSpecialType: ['协议类型'],
    sampleRate: 30.72e6
  },
  '被复线': {
    signalType: '数据报文信号',
    signalSpecialType: ['调制样式'],
    sampleRate: 50e6
  },
  '视频线缆': {
    signalType: '视频图传信号',
    signalSpecialType: ['分辨率', '刷新率'],
    sampleRate: 50e6
  }
}

// 新增：定义传输介质到信号特有字段的映射
const signalSpecialTypeOptions = {
  '串行通信线': ['9600', '14400', '19200', '38400', '56000'],
  '网线': ['20%', '40%', '60%', '80%', '100%'],
  '被复线': ['音频', '图片'],
  '视频线缆': ['59hz', '60hz']
}

// 计算当前选中介质对应的信号特有字段选项
const currentSignalSpecialTypeOptions = computed(() => {
  const selectedOption = mediumDict.value.find(dict => dict.value === searchParams.medium)
  const mediumLabel = selectedOption ? selectedOption.label : ''
  return signalSpecialTypeOptions[mediumLabel] || []
})

// 计算 Rigol 表单当前选中介质对应的信号特有字段选项
const currentRigolSignalSpecialTypeOptions = computed(() => {
  const selectedOption = mediumDict.value.find(dict => dict.value === rigolFormData.medium)
  const mediumLabel = selectedOption ? selectedOption.label : ''
  return signalSpecialTypeOptions[mediumLabel] || []
})

const featureChartRef = ref<HTMLElement | null>(null)
let featureChart: echarts.ECharts | null = null

const featureExtractionLoading = ref(false)
const featureExtractionResult = ref<any>(null)

// 双计时器
const isCollectTimerRunning = ref(false)
const collectElapsedTime = ref(0)
let collectTimerInterval: NodeJS.Timeout | null = null
const isFeatureTimerRunning = ref(false)
const featureElapsedTime = ref(0)
let featureTimerInterval: NodeJS.Timeout | null = null

const metricNames = {
  snr: '信噪比 (SNR)',
  mse: '均方误差 (MSE)',
  psnr: '峰值信噪比 (PSNR)',
  si_sdr: '尺度不变信噪比 (SI-SDR)'
}

// ==================== 搜索与筛选逻辑 (新增/修改) ====================

// 计算属性：根据选择过滤传输介质
const filteredMediumDict = computed(() => {
  let availableMediums: string[] = []
  if (searchParams.signalType) {
    const selectedSignalType = signalTypeDict.value.find(
      (dict) => dict.value === searchParams.signalType
    )?.label
    Object.entries(mediumPresets).forEach(([mediumName, config]) => {
      if (config.signalType === selectedSignalType) {
        availableMediums.push(mediumName)
      }
    })
  } else {
    availableMediums = mediumDict.value.map((d) => d.label)
  }
  return mediumDict.value.filter((dict) => availableMediums.includes(dict.label))
})

// 计算属性：根据选择过滤信号类型
const filteredSignalTypeDict = computed(() => {
  if (searchParams.medium) {
    const selectedMedium = mediumDict.value.find((dict) => dict.value === searchParams.medium)?.label
    const config = mediumPresets[selectedMedium]
    if (config) {
      return signalTypeDict.value.filter((dict) => dict.label === config.signalType)
    }
  }
  return signalTypeDict.value
})

/** 信号类型变化处理 */
const handleSignalTypeChange = (selectedValue: string) => {
  searchParams.medium = undefined
  if (selectedValue) {
    const selectedSignalType = signalTypeDict.value.find(
      (dict) => dict.value === selectedValue
    )?.label
    const matchingMedium = Object.entries(mediumPresets).find(
      ([_, config]) => config.signalType === selectedSignalType
    )
    if (matchingMedium) {
      const [mediumName] = matchingMedium
      const mediumOption = mediumDict.value.find((dict) => dict.label === mediumName)
      if (mediumOption) {
        searchParams.medium = String(mediumOption.value)
        // 自动选择后，可能需要进一步触发介质变化的逻辑
        handleMediumChange(searchParams.medium)
      }
    }
  }
}

/** 传输介质变化处理 */
const handleMediumChange = (selectedValue: string) => {
  if (selectedValue) {
    const selectedMedium = mediumDict.value.find((dict) => dict.value === selectedValue)?.label
    const config = mediumPresets[selectedMedium as keyof typeof mediumPresets]
    if (config) {
      const signalTypeOption = signalTypeDict.value.find((dict) => dict.label === config.signalType)
      if (signalTypeOption) {
        searchParams.signalType = String(signalTypeOption.value)
      }
    }
  } else {
    searchParams.signalType = undefined
  }
}


/** 搜索按钮操作 */
const handleSearch = () => {
  // 搜索逻辑依赖于 computed property `filteredRecords`, 所以这里可以是一个空函数或用于触发其他事件
  message.success('已应用筛选条件！')
}

/** 重置按钮操作 */
const resetSearch = () => {
  queryFormRef.value.resetFields()
  // 手动重置计算属性可能依赖的字段
  searchParams.signalType = undefined
  searchParams.medium = undefined
}

// ==================== 数据采集核心逻辑 (Rigol) ====================

const handleRigolMediumChange = (selectedValue: string) => {
  const selectedOption = mediumDict.value.find((dict) => dict.value === selectedValue)
  const presetKey = selectedOption ? (selectedOption.label as keyof typeof mediumPresets) : null
  if (!presetKey) return
  const config = mediumPresets[presetKey]

  if (config) {
    rigolFormData.sampleRate = config.sampleRate
    const signalTypePreset = signalTypeDict.value.find((dict) => dict.label === config.signalType)
    rigolFormData.signalType = signalTypePreset ? signalTypePreset.value : undefined
    
    // 新增：根据选择的传输介质自动填充信号特有字段
    const specialTypeOptions = signalSpecialTypeOptions[presetKey]
    if (specialTypeOptions && specialTypeOptions.length > 0) {
      rigolFormData.signalParamValue = specialTypeOptions[0] // 默认选择第一个选项
    } else {
      rigolFormData.signalParamValue = '' // 如果没有对应的选项，则清空
    }
  } else {
    rigolFormData.signalType = undefined
    rigolFormData.signalParamValue = ''
  }
}

const connectDevice = async () => {
  connectLoading.value = true
  try {
    await connectRigol({ ip: rigolFormData.ip })
    ElMessage.success('设备连接成功！')
    isDeviceConnected.value = true
  } catch (error) {
    console.error('连接设备失败', error)
  } finally {
    connectLoading.value = false
  }
}

const disconnectDevice = async () => {
  try {
    await ElMessageBox.confirm('确定要断开与示波器的连接吗？', '提示', { type: 'warning' })
    await disconnectRigol()
    ElMessage.info('已断开连接。')
    isDeviceConnected.value = false
  } catch (error) {
    if (error !== 'cancel') {
      console.error('断开连接失败', error)
    }
  }
}

const submitRigolForm = async () => {
  if (!isDeviceConnected.value) {
    ElMessage.warning('请先连接设备！')
    return
  }
  const valid = await rigolFormRef.value.validate()
  if (!valid) return

  isCapturing.value = true // 开始采集，显示遮罩
  captureStatusMessage.value = '正在启动采集任务...'

  try {
    // 【关键修改】确保此处的字段名与 rigolCapture.ts 中的 RigolCaptureReq 接口完全匹配
    const apiData: RigolCaptureReq = {
      channel: rigolFormData.channel,
      sample_depth: rigolFormData.sampleDepth,
      sample_rate: rigolFormData.sampleRate,
      filename: rigolFormData.filename,
      signal_type: rigolFormData.signalType,       // 修正: signalType -> signal_type
      medium: rigolFormData.medium,
      signal_param_value: rigolFormData.signalParamValue // 修正: signalParamValue -> signal_param_value
    }
    // 1. 调用开始采集接口
    const startRes = await startRigolCapture(apiData)

    // 2. 拿到 taskId，开始轮询
    if (startRes && startRes.task_id) {
      captureStatusMessage.value = '任务已启动，等待设备响应...'
      pollTaskStatus(startRes.task_id)
    } else {
      throw new Error('未能获取到采集任务ID')
    }
  } catch (error: any) {
    console.error('启动 Rigol 采集失败', error)
    isCapturing.value = false // 隐藏遮罩
    ElMessage.error(`启动采集任务失败: ${error.message}`)
  }
}

// 新增：轮询任务状态的函数
const pollTaskStatus = (taskId: string) => {
  pollingInterval = setInterval(async () => {
    try {
      const statusRes = await getRigolCaptureStatus(taskId)
      captureStatusMessage.value = statusRes.message || '正在采集中...'

      if (statusRes.status === 'completed') {
        stopPolling()
        isCapturing.value = false
        ElMessage.success('采集成功！文件已保存，记录已更新。')
        await fetchAllRecords() // 刷新列表
      } else if (statusRes.status === 'failed') {
        stopPolling()
        isCapturing.value = false
        ElMessage.error(`采集失败: ${statusRes.message}`)
      }
      // 如果状态是 running 或 pending，则继续轮询
    } catch (error: any) {
      console.error('轮询采集状态失败', error)
      stopPolling()
      isCapturing.value = false
      ElMessage.error('轮询采集状态失败，请检查网络或联系管理员。')
    }
  }, 20000) // 每 20 秒轮询一次
}

// ==================== 数据分析核心逻辑 ====================

const fetchAllRecords = async () => {
  pageLoading.value = true
  const BATCH_SIZE = 100
  let allData: CsvRecordsVO[] = []
  try {
    const firstPageResponse = await CsvRecordsApi.getCsvRecordsPage({
      pageNo: 1,
      pageSize: BATCH_SIZE
    })
    allData = firstPageResponse.list
    const totalRecords = firstPageResponse.total
    const totalPages = Math.ceil(totalRecords / BATCH_SIZE)

    if (totalPages > 1) {
      const pagePromises = []
      for (let page = 2; page <= totalPages; page++) {
        pagePromises.push(CsvRecordsApi.getCsvRecordsPage({ pageNo: page, pageSize: BATCH_SIZE }))
      }
      const remainingPagesResponses = await Promise.all(pagePromises)
      remainingPagesResponses.forEach((response) => {
        allData.push(...response.list)
      })
    }
    allRecords.value = allData
  } catch (error: any) {
    console.error('获取所有记录时发生严重错误:', error)
    message.error('获取记录列表失败，请检查网络或联系管理员。')
  } finally {
    pageLoading.value = false
  }
}

const handleRecordSelectionChange = (row: CsvRecordsVO) => {
  if (row && row.id !== selectedRecordId.value) {
    selectedRecordId.value = row.id
    recordDetails.value = row
    featureExtractionResult.value = null
    featureChart?.dispose()
    featureChart = null
  }
}

const tableRowClassName = ({ row }: { row: CsvRecordsVO }) => {
  if (row.id === selectedRecordId.value) {
    return 'selected-row'
  }
  return ''
}


// ECharts 绘图函数
const drawFeatureExtractionChart = (resultData: any) => {
  if (!featureChartRef.value || !resultData?.result) return
  featureChart = echarts.init(featureChartRef.value)
  const {
    input_signal,
    original_signal,
    extracted_feature,
    heatmap_curve: heatmapCurve // 修正：将 heatmap_curve 别名为 heatmapCurve
  } = resultData.result
  
  const timeAxisData = Array.from({ length: input_signal.data.length }, (_, i) => i)

  const option = {
    title: { text: '特征提取与可解释性分析', left: 'center' },
    tooltip: { 
      trigger: 'axis', 
      axisPointer: { 
        type: 'line',
        link: [{ xAxisIndex: 'all' }] // 链接所有x轴以同步工具提示
      } 
    },
    legend: { top: 30, data: ['带噪原始信号', '原始信号', '提取后信号', '热力图曲线'] },
    dataZoom: [
      { type: 'inside', xAxisIndex: [0, 1, 2, 3] }, // 控制所有4个图表
      { type: 'slider', xAxisIndex: [0, 1, 2, 3], top: '92%', height: 30 }
    ],
    grid: [
      { top: '12%', left: '8%', right: '5%', height: '18%' },
      { top: '33%', left: '8%', right: '5%', height: '18%' },
      { top: '54%', left: '8%', right: '5%', height: '18%' },
      { top: '75%', left: '8%', right: '5%', height: '18%' } // 第4个网格
    ],
    xAxis: [
      { type: 'category', gridIndex: 0, data: timeAxisData, axisLabel: { show: false }, axisPointer: { show: true } },
      { type: 'category', gridIndex: 1, data: timeAxisData, axisLabel: { show: false }, axisPointer: { show: true } },
      { type: 'category', gridIndex: 2, data: timeAxisData, axisLabel: { show: false }, axisPointer: { show: true } },
      { type: 'category', gridIndex: 3, data: timeAxisData, name: '数据点', axisPointer: { show: true } } // 第4个x轴
    ],
    yAxis: [
      { type: 'value', gridIndex: 0, name: '带噪信号', nameLocation: 'middle', nameGap: 45, axisLabel: { formatter: '{value} V' } },
      { type: 'value', gridIndex: 1, name: '原始信号', nameLocation: 'middle', nameGap: 45, axisLabel: { formatter: '{value} V' } },
      { type: 'value', gridIndex: 2, name: '提取信号', nameLocation: 'middle', nameGap: 45, axisLabel: { formatter: '{value} V' } },
      { type: 'value', gridIndex: 3, name: '热力值', nameLocation: 'middle', nameGap: 45 } // 第4个y轴
    ],
    series: [
      {
        name: '带噪原始信号',
        type: 'line',
        data: input_signal.data,
        smooth: true,
        showSymbol: false,
        lineStyle: { color: '#73c0de' },
        xAxisIndex: 0,
        yAxisIndex: 0
      },
      {
        name: '原始信号',
        type: 'line',
        data: original_signal.data,
        smooth: true,
        showSymbol: false,
        lineStyle: { color: '#91cc75', type: 'dashed' },
        xAxisIndex: 1,
        yAxisIndex: 1
      },
      {
        name: '提取后信号',
        type: 'line',
        data: extracted_feature.data,
        smooth: true,
        showSymbol: false,
        lineStyle: { color: '#fc8452' },
        xAxisIndex: 2,
        yAxisIndex: 2
      },
      // 添加第4个系列用于热力图
      {
        name: '热力图曲线',
        type: 'line',
        data: heatmapCurve.data,
        smooth: true,
        showSymbol: false,
        lineStyle: { color: '#d73027' },
        areaStyle: { // 添加区域样式使其看起来更像热图
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [{
                offset: 0,
                color: 'rgba(215, 48, 39, 0.5)'
            }, {
                offset: 1,
                color: 'rgba(215, 48, 39, 0)'
            }])
        },
        xAxisIndex: 3,
        yAxisIndex: 3
      }
    ]
  }
  featureChart.setOption(option)
}


// 指标计算辅助函数
const getDeltaValue = (after: number, before: number): string => {
  if (after == null || before == null) return 'N/A'
  const delta = after - before
  return `${delta > 0 ? '+' : ''}${delta.toFixed(4)}`
}

const getChangeType = (
  after: number,
  before: number,
  lowerIsBetter = false
): 'success' | 'danger' => {
  if (lowerIsBetter) {
    return after < before ? 'success' : 'danger'
  }
  return after > before ? 'success' : 'danger'
}

// 分析API调用
const runFeatureExtraction = async () => {
  if (!recordDetails.value) return message.warning('请先从上方表格中选择一条记录！')
  const modelType =
    mediumToModelTypeMap[recordDetails.value.medium as keyof typeof mediumToModelTypeMap]
  if (!modelType) return message.error(`无法识别的传输介质: ${recordDetails.value.medium}`)

  featureExtractionLoading.value = true
  featureExtractionResult.value = null
  featureChart?.dispose()
  try {
    const result = await AnalysisApi.executeFeatureExtraction({
      filePath: recordDetails.value.csvFilePath,
      modelType: modelType
    })

    console.log('从后端接收到的完整特征提取结果:', JSON.stringify(result, null, 2));

    featureExtractionResult.value = result
    message.success('特征提取完成！')
    await nextTick()
    drawFeatureExtractionChart(result)
  } catch (error) {
    message.error('特征提取失败！')
  } finally {
    featureExtractionLoading.value = false
  }
}

// 计时器函数
const startCollectTimer = () => {
  isCollectTimerRunning.value = true
  collectElapsedTime.value = 0
  collectTimerInterval = setInterval(() => {
    collectElapsedTime.value++
  }, 1000)
  message.success('采集计时开始！')
}
const stopCollectTimer = () => {
  isCollectTimerRunning.value = false
  if (collectTimerInterval) {
    clearInterval(collectTimerInterval)
    collectTimerInterval = null
  }
  message.info(`采集完成，用时：${formatTimerTime(collectElapsedTime.value)}`)
}
const resetCollectTimer = () => {
  stopCollectTimer()
  collectElapsedTime.value = 0
}
const startFeatureTimer = () => {
  isFeatureTimerRunning.value = true
  featureElapsedTime.value = 0
  featureTimerInterval = setInterval(() => {
    featureElapsedTime.value++
  }, 1000)
  message.success('特征提取计时开始！')
}
const stopFeatureTimer = () => {
  isFeatureTimerRunning.value = false
  if (featureTimerInterval) {
    clearInterval(featureTimerInterval)
    featureTimerInterval = null
  }
  message.info(`特征提取完成，用时：${formatTimerTime(featureElapsedTime.value)}`)
}
const resetFeatureTimer = () => {
  stopFeatureTimer()
  featureElapsedTime.value = 0
}
const formatTimerTime = (seconds: number) => {
  const mins = Math.floor(seconds / 60)
  const secs = seconds % 60
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`
}

// 搜索过滤
const filteredRecords = computed(() => {
  let records = allRecords.value

  // 根据文件名筛选
  if (searchParams.fileName) {
    records = records.filter((r) =>
      r.fileName.toLowerCase().includes(searchParams.fileName!.toLowerCase())
    )
  }

  // 根据信号类型筛选
  if (searchParams.signalType) {
    const selectedLabel = signalTypeDict.value.find(
      (d) => d.value === searchParams.signalType
    )?.label
    if (selectedLabel) {
      records = records.filter((r) => r.signalType === selectedLabel)
    }
  }

  // 根据传输介质筛选
  if (searchParams.medium) {
    const selectedLabel = mediumDict.value.find((d) => d.value === searchParams.medium)?.label
    if (selectedLabel) {
      records = records.filter((r) => r.medium === selectedLabel)
    }
  }

  // 根据采集时间筛选
  if (searchParams.createTime && searchParams.createTime.length === 2) {
    const startTime = new Date(searchParams.createTime[0]).getTime()
    const endTime = new Date(searchParams.createTime[1]).getTime()
    records = records.filter((record) => {
      const dateValue = record.createTime || record.processedAt
      if (!dateValue) {
        return false
      }
      const recordTime = new Date(dateValue).getTime()
      return !isNaN(recordTime) && recordTime >= startTime && recordTime <= endTime
    })
  }

  return records
})

// ==================== 生命周期钩子 ====================

onMounted(() => {
  fetchAllRecords()
  window.addEventListener('resize', () => {
    featureChart?.resize()
  })
})

onBeforeUnmount(() => {
  featureChart?.dispose()
  window.removeEventListener('resize', () => {
    featureChart?.resize()
  })
  if (collectTimerInterval) clearInterval(collectTimerInterval)
  if (featureTimerInterval) clearInterval(featureTimerInterval)
  stopPolling() // 新增：组件卸载时停止轮询
})
</script>

<style scoped>
/* Styles from Analysis.vue */
.analysis-page {
  padding: 20px;
  max-width: 1600px;
  margin: 0 auto;
  background-color: #f5f7fa;
}
.selection-card,
.analysis-section,
.metrics-card,
.timer-card {
  border-radius: 8px;
}
.analysis-card {
  height: 100%;
  border-radius: 8px;
}
.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-weight: bold;
  font-size: 16px;
}
.header-left,
.header-right {
  display: flex;
  align-items: center;
}
.ml-auto {
  margin-left: auto;
}
.analysis-content {
  min-height: 650px; /* 调整高度以适应热力图 */
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
}
.chart-container {
  width: 100%;
  height: 600px; /* 增加高度以容纳4个图表 */
  border: 1px solid #e4e7ed;
  border-radius: 4px;
  background-color: #ffffff;
}
.feature-result {
  width: 100%;
}
:deep(.el-table__row.selected-row),
:deep(.el-table__row.selected-row td) {
  background-color: #ecf5ff !important;
}
:deep(.el-table__row.selected-row) {
  border-left: 4px solid #409eff !important;
}
:deep(.el-table__row:hover) {
  background-color: #f5f7fa !important;
  cursor: pointer;
}
.selected-text {
  font-weight: bold;
  color: #409eff;
}
.file-name-cell {
  display: flex;
  align-items: center;
}
.selection-hint {
  margin-bottom: 15px;
}
.analysis-card:hover {
  transform: translateY(-2px);
  transition: transform 0.2s ease-in-out;
}
:deep(.el-descriptions__label) {
  font-weight: 600;
}
:deep(.el-descriptions__content) {
  font-size: 14px;
}
.timer-card .countdown-section {
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  padding: 16px;
  background: linear-gradient(135deg, #f8f9fa 0%, #ffffff 100%);
  transition: all 0.3s ease;
}
.timer-card .countdown-section:hover {
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
  transform: translateY(-2px);
}
.timer-card .countdown-header {
  display: flex;
  align-items: center;
  margin-bottom: 12px;
  font-weight: 600;
  font-size: 14px;
  color: #606266;
}
.timer-card .countdown-display {
  display: flex;
  justify-content: center;
  margin-bottom: 16px;
}
.timer-card .countdown-controls {
  display: flex;
  gap: 8px;
  justify-content: center;
  align-items: center;
  flex-wrap: wrap;
}
.timer-card .timer-display {
  font-family: 'Courier New', monospace;
  font-size: 20px;
  font-weight: bold;
  min-width: 80px;
  text-align: center;
  border-radius: 6px;
  transition: all 0.3s ease;
}
.el-tag.timer-display {
  padding: 8px 16px;
  font-size: 18px;
}
.timer-display.active-timer {
  animation: timer-pulse 2s infinite ease-in-out;
  box-shadow: 0 0 10px rgba(64, 158, 255, 0.6);
}
@keyframes timer-pulse {
  0%,
  100% {
    transform: scale(1);
    opacity: 1;
  }
  50% {
    transform: scale(1.05);
    opacity: 0.8;
  }
}
.analysis-button {
  position: relative;
  font-weight: 600 !important;
  font-size: 16px !important;
  padding: 12px 24px !important;
  border-radius: 8px !important;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15) !important;
  transition: all 0.3s ease !important;
  overflow: hidden;
  border: none !important;
}
.analysis-button.el-button--success {
  background: linear-gradient(135deg, #67c23a 0%, #e6a23c 100%) !important;
}
.analysis-button:not(:disabled):not(.is-loading) {
  animation: pulse-success 2s infinite;
}
.analysis-button:disabled,
.analysis-button.is-loading {
  animation: none !important;
}
@keyframes pulse-success {
  0% {
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15), 0 0 0 0 rgba(103, 194, 58, 0.7);
  }
  70% {
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15), 0 0 0 10px rgba(103, 194, 58, 0);
  }
  100% {
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15), 0 0 0 0 rgba(103, 194, 58, 0);
  }
}

/* Styles from new index.vue */
.w-full {
  width: 100%;
}
.mb-4 {
  margin-bottom: 20px;
}
.flex {
  display: flex;
}
.items-center {
  align-items: center;
}
.fullscreen-loading {
  position: fixed;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background-color: rgba(0, 0, 0, 0.7);
  display: flex;
  justify-content: center;
  align-items: center;
  z-index: 9999;
  color: white;
  flex-direction: column;
}
.loading-content {
  text-align: center;
}
.loading-text {
  font-size: 20px;
  margin-top: 15px;
}
.loading-subtext {
  font-size: 14px;
  color: #a0a0a0;
  margin-top: 8px;
}
</style>

