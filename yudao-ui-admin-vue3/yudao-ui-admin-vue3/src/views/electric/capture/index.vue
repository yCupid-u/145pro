<template>
  <div class="p-4">
    <el-card class="mb-4">
      <template #header>
        <div class="card-header">
          <span>设备状态与控制</span>
        </div>
      </template>
      <div class="flex items-center">
        <el-tag :type="deviceStatus.type" size="large" class="mr-4">
          <i :class="deviceStatus.icon" class="mr-1"></i>
          {{ deviceStatus.text }}
        </el-tag>
        <el-button @click="handleConnectDevice" :loading="deviceConnecting" :disabled="isConnected">
          连接设备
        </el-button>
        <el-button @click="handleDisconnectDevice" :disabled="!isConnected">断开设备</el-button>
        <span class="ml-4 text-gray-500 text-sm">当前设备: Signal Hound SM200C</span>
      </div>
    </el-card>

    <el-row :gutter="20">
      <el-col :span="9">
        <el-card class="mb-4">
          <template #header>
            <div class="card-header">
              <span>采集参数配置</span>
            </div>
          </template>
          <el-form ref="formRef" :model="formData" :rules="formRules" label-width="150px" v-loading="formLoading">
            <el-form-item label="信号传输介质" prop="medium">
              <el-select
                v-model="formData.medium"
                :disabled="isCapturing"
                placeholder="请选择信号传输介质"
                class="w-full"
                @change="handleMediumChange"
              >
                <el-option
                  v-for="dict in mediumDict"
                  :key="dict.value"
                  :label="dict.label"
                  :value="dict.value"
                />
              </el-select>
            </el-form-item>
            <el-form-item label="采集时长 (秒)" prop="durationS">
              <el-input-number v-model="formData.durationS" :disabled="isCapturing" placeholder="请输入采集时长" class="w-full" :min="1" />
            </el-form-item>
            <el-form-item label="文件名" prop="fileName">
              <el-input v-model="formData.fileName" :disabled="isCapturing" placeholder="请输入文件名" class="w-full"/>
            </el-form-item>
            <el-form-item label="采样率 (Hz)" prop="sampleRate">
               <el-input-number
                 v-model="formData.sampleRate"
                 :disabled="isCapturing"
                 placeholder="由传输介质自动确定，可手动修改"
                 class="w-full" />
            </el-form-item>
             <el-form-item label="中心频率 (Hz)" prop="centerFrequency">
              <el-input-number v-model="formData.centerFrequency" :disabled="isCapturing" placeholder="由传输介质自动确定，可手动修改" class="w-full" />
            </el-form-item>
            <el-form-item label="带宽 (Hz)" prop="bandwidth">
              <el-input-number v-model="formData.bandwidth" :disabled="isCapturing" placeholder="由传输介质自动确定，可手动修改" class="w-full" />
            </el-form-item>
            <el-form-item label="参考电平 (dBm)" prop="referenceLevel">
              <el-input-number v-model="formData.referenceLevel" :disabled="isCapturing" placeholder="由传输介质自动确定，可手动修改" class="w-full" />
            </el-form-item>
            <!-- <el-form-item label="信号类型" prop="signalType">
              <el-select v-model="formData.signalType" :disabled="isCapturing" placeholder="由传输介质自动确定，可手动修改" class="w-full">
                <el-option
                  v-for="dict in signalTypeDict"
                  :key="dict.value"
                  :label="dict.label"
                  :value="dict.value"
                />
              </el-select>
            </el-form-item> -->
            <!-- <el-form-item label="信号特殊类型" prop="signalSpecialType">
              <el-input 
                v-model="formData.signalSpecialType" 
                :disabled="isCapturing" 
                placeholder="请输入信号特殊类型（可选）" 
                class="w-full"
                clearable
              />
            </el-form-item> -->
            <el-form-item label="信号注入" prop="signalInject">
              <el-select v-model="formData.signalInject" :disabled="isCapturing" placeholder="请选择是否注入信号" class="w-full">
                <el-option label="无" value="无" />
                <el-option label="注入电磁背景信号" value="注入电磁背景信号" />
              </el-select>
            </el-form-item>
            <el-form-item>
              <el-button v-if="!isCapturing" type="primary" @click="submitForm" :loading="formLoading">开始采集</el-button>
              <el-button v-else type="danger" @click="stopForm">停止采集</el-button>
            </el-form-item>
          </el-form>
        </el-card>

        <el-card v-if="isCapturing">
          <template #header>
            <div class="card-header">
              <span>实时采集监控</span>
            </div>
          </template>
          <div class="p-4">
            <el-progress :percentage="captureProgress" :stroke-width="20" striped striped-flow :duration="10" status="success" class="mb-4" />
            <el-descriptions :column="1" border>
              <el-descriptions-item label="当前状态">
                <el-tag :type="captureStatusTagType">{{ captureStatus.message }}</el-tag>
              </el-descriptions-item>
              <el-descriptions-item label="当前进度">{{ captureProgress }}%</el-descriptions-item>
              <el-descriptions-item label="任务ID">{{ currentCaptureId }}</el-descriptions-item>
            </el-descriptions>
          </div>
        </el-card>
      </el-col>

      <el-col :span="14">
        <el-card>
          <template #header>
            <div class="card-header">
              <span>采集样本历史</span>
              <el-button type="primary" link @click="getHistory">
                <Icon icon="ep:refresh" class="mr-5px" /> 刷新
              </el-button>
            </div>
          </template>
          <ContentWrap>
            <!-- 搜索表单 -->
            <el-form
              class="-mb-15px"
              :model="queryParams"
              ref="queryFormRef"
              :inline="true"
              label-width="88px"
              v-show="false"
              >
              <el-form-item label="文件名" prop="fileName">
                <el-input
                  v-model="queryParams.fileName"
                  placeholder="请输入文件名"
                  clearable
                  @keyup.enter="handleQuery"
                  class="!w-240px"
                />
              </el-form-item>
              <el-form-item label="传输介质" prop="medium">
                <el-select
                  v-model="queryParams.medium"
                  placeholder="请选择传输介质"
                  clearable
                  class="!w-240px"
                  @change="handleSearchMediumChange"
                >
                  <el-option
                    v-for="dict in filteredMediumDict"
                    :key="dict.value"
                    :label="dict.label"
                    :value="dict.value"
                  />
                </el-select>
              </el-form-item>
              <!-- <el-form-item label="信号类型" prop="signalType">
                <el-select
                  v-model="queryParams.signalType"
                  placeholder="请选择信号类型"
                  clearable
                  class="!w-240px"
                  @change="handleSignalTypeChange"
                >
                  <el-option
                    v-for="dict in filteredSignalTypeDict"
                    :key="dict.value"
                    :label="dict.label"
                    :value="dict.value"
                  />
                </el-select>
              </el-form-item> -->
              <el-form-item label="创建时间" prop="createTime">
                <el-date-picker
                  v-model="queryParams.createTime"
                  value-format="YYYY-MM-DD HH:mm:ss"
                  type="daterange"
                  start-placeholder="开始日期"
                  end-placeholder="结束日期"
                  :default-time="[new Date('1 00:00:00'), new Date('1 23:59:59')]"
                  class="!w-220px"
                />
              </el-form-item>
              <el-form-item>
                <el-button @click="handleQuery"><Icon icon="ep:search" class="mr-5px" /> 搜索</el-button>
                <el-button @click="resetQuery"><Icon icon="ep:refresh" class="mr-5px" /> 重置</el-button>
              </el-form-item>
            </el-form>

            <el-table v-loading="historyLoading" :data="historyList" height="600">
              <el-table-column label="编号" align="center" prop="id" width="80" />
              <el-table-column label="文件名" align="center" prop="fileName" show-overflow-tooltip />
              <!-- <el-table-column label="信号类型" align="center" prop="signalType" /> -->
              <!-- <el-table-column label="信号特殊类型" align="center" prop="signalSpecialType" width="80">
                <template #default="{ row }">
                  <span>{{ row.signalSpecialType || '-' }}</span>
                </template>
              </el-table-column> -->
              
              <el-table-column label="采集时间" align="center" prop="createTime" width="150">
                  <template #default="{ row }">
                    <span>{{ formatDate(row.createTime) }}</span>
                  </template>
              </el-table-column>
              <el-table-column label="操作" align="center" width="100">
                <template #default="scope">
                  <el-button
                    link
                    type="danger"
                    @click="handleHistoryDelete(scope.row.id)"
                    v-hasPermi="['electric:iq-sample:delete']"
                  >
                    删除
                  </el-button>
                </template>
              </el-table-column>
            </el-table>
            <Pagination
              :total="historyTotal"
              v-model:page="queryParams.pageNo"
              v-model:limit="queryParams.pageSize"
              @pagination="getHistory"
              :pager-count="3"
              class="mt-4"
            />
          </ContentWrap>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts" >
import { ref, reactive, onMounted, onUnmounted, computed } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance } from 'element-plus'
import {
  connectDevice,
  disconnectDevice,
  startCapture,
  getCaptureStatus,
  stopCapture
} from '@/api/electric/capture'
import { IqSampleApi } from '@/api/electric/iqSample'
import type { CaptureTaskCreateReqVO, CaptureStatusInfo, CaptureTaskInfo } from '@/api/electric/capture/types'
import type { IqSampleVO } from '@/api/electric/iqSample'
import { formatDate } from '@/utils/formatTime'
import { getDictOptions, DictDataType } from '@/utils/dict'

defineOptions({ name: 'Iq' })

// --- 状态管理 ---
const formLoading = ref(false)
const isCapturing = ref(false)
const formRef = ref()
const queryFormRef = ref<FormInstance>()
let pollingInterval: number | null = null

// --- 设备状态 ---
const deviceConnecting = ref(false)
const deviceStatus = reactive({
  type: 'danger' as 'success' | 'danger',
  text: '设备未连接',
  icon: 'el-icon-remove'
})
const isConnected = computed(() => deviceStatus.type === 'success')

const handleConnectDevice = async () => {
  deviceConnecting.value = true
  try {
    await connectDevice()
    deviceStatus.type = 'success'
    deviceStatus.text = '设备已连接'
    deviceStatus.icon = 'el-icon-success'
    ElMessage.success('设备连接成功')
  } catch (error) {
    console.error("设备连接失败", error)
    ElMessage.error('设备连接失败，请检查Python服务是否正常运行。')
  } finally {
    deviceConnecting.value = false
  }
}

const handleDisconnectDevice = async () => {
  if (isCapturing.value) {
    ElMessage.warning('采集中，无法断开设备！')
    return
  }
  try {
    await ElMessageBox.confirm('确定要断开设备连接吗？', '提示', { type: 'warning' })
    await disconnectDevice()
    deviceStatus.type = 'danger'
    deviceStatus.text = '设备未连接'
    deviceStatus.icon = 'el-icon-remove'
    ElMessage.info('设备已断开')
  } catch(error) {
    if (error !== 'cancel') {
        console.error("设备断开失败", error)
        ElMessage.error('设备断开失败，请稍后重试。')
    }
  }
}

// --- 参数配置 ---
const mediumDict = ref<DictDataType[]>(getDictOptions('medium_type'))
const signalTypeDict = ref<DictDataType[]>(getDictOptions('electric_type'))

const formData = reactive<any>({
  centerFrequency: 10e6,
  sampleRate: 30.72e6,
  bandwidth: 5000e3,
  durationS: 10, // 用户输入：采集时长（秒）
  referenceLevel: -25,
  fileName: 'Capture_' + new Date().getTime(),
  medium: undefined,
  signalType: undefined,
  signalSpecialType: undefined,
  signalInject: undefined // 新增字段
})

const formRules = reactive({
  fileName: [{ required: true, message: '文件名不能为空', trigger: 'blur' }],
  medium: [{ required: true, message: '信号传输介质不能为空', trigger: 'change' }],
  durationS: [{ required: true, message: '采集时长不能为空', trigger: 'blur' }],
})

const mediumPresets = {
  '串行通信线': {
    centerFrequency: 350000,
    bandwidth: 500000,
    sampleRate: 3.125e6,
    referenceLevel: -20,
    signalType: '指令控制报文'
  },
  '网线': {
    centerFrequency: 10000000,
    bandwidth: 5000000,
    sampleRate: 30.72e6,
    referenceLevel: -10,
    signalType: '数据报文信号'
  },
  '被复线': {
    centerFrequency: 20000000,
    bandwidth: 40000000,
    sampleRate: 50e6,
    referenceLevel: -10,
    signalType: '数据报文信号'
  },
  '视频线缆': {
    centerFrequency: 150e6,
    bandwidth: 20e6,
    sampleRate: 50e6,
    referenceLevel: -30,
    signalType: '视频图传信号'
  }
}

const handleMediumChange = (selectedValue: string) => {
  const selectedOption = mediumDict.value.find(dict => dict.value === selectedValue);
  const presetKey = selectedOption ? selectedOption.label : '';
  const config = mediumPresets[presetKey];

  if (config) {
    formData.centerFrequency = config.centerFrequency;
    formData.bandwidth = config.bandwidth;
    formData.sampleRate = config.sampleRate;
    formData.referenceLevel = config.referenceLevel;
    
    const signalTypePreset = signalTypeDict.value.find(dict => dict.label === config.signalType);
    formData.signalType = signalTypePreset ? signalTypePreset.value : undefined;
  } else {
    formData.signalType = undefined;
  }
}

/** 搜索用的传输介质变化处理 */
const handleSearchMediumChange = (selectedValue: string) => {
  if (!selectedValue) {
    queryParams.signalType = undefined
    return
  }
  
  const selectedOption = mediumDict.value.find(dict => dict.value === selectedValue)
  const presetKey = selectedOption ? selectedOption.label : ''
  const config = mediumPresets[presetKey]

  if (config) {
    const signalTypePreset = signalTypeDict.value.find(dict => dict.label === config.signalType)
    queryParams.signalType = signalTypePreset ? String(signalTypePreset.value) : undefined
  } else {
    queryParams.signalType = undefined
  }
}

/** 搜索用的信号类型变化处理 */
const handleSignalTypeChange = (selectedValue: string) => {
  if (!selectedValue) {
    queryParams.medium = undefined
    return
  }
  
  const selectedSignalType = signalTypeDict.value.find(dict => dict.value === selectedValue)
  if (!selectedSignalType) {
    queryParams.medium = undefined
    return
  }
  
  // 查找对应的传输介质
  const matchingMedium = Object.entries(mediumPresets).find(([_, config]) => {
    return config.signalType === selectedSignalType.label
  })
  
  if (matchingMedium) {
    const [mediumName] = matchingMedium
    const mediumOption = mediumDict.value.find(dict => dict.label === mediumName)
    
    if (mediumOption) {
      queryParams.medium = String(mediumOption.value)
    }
  } else {
    // 如果没有找到匹配的传输介质，清空
    queryParams.medium = undefined
  }
}

// --- 实时监控 ---
const captureProgress = ref(0)
const captureStatus = ref<Partial<CaptureStatusInfo>>({ message: '准备中...' })
let currentCaptureId = ref('')
const captureStatusTagType = computed(() => {
    switch(captureStatus.value.status) {
        case 'running': return 'primary';
        case 'completed': return 'success';
        case 'failed': return 'danger';
        case 'stopped': return 'warning';
        default: return 'info';
    }
})

// --- 历史记录 ---
const historyLoading = ref(true)
const historyList = ref<IqSampleVO[]>([])
const historyTotal = ref(0)
const queryParams = reactive({ 
  pageNo: 1, 
  pageSize: 10,
  fileName: undefined as string | undefined,
  medium: undefined as string | undefined,
  signalType: undefined as string | undefined,
  createTime: []
})

// 计算属性：根据选择的信号类型过滤传输介质
const filteredMediumDict = computed(() => {
  if (!queryParams.signalType) {
    return mediumDict.value
  }
  
  const selectedSignalType = signalTypeDict.value.find(dict => dict.value === queryParams.signalType)
  if (!selectedSignalType) {
    return mediumDict.value
  }
  
  // 找到对应的传输介质
  const availableMediums: string[] = []
  Object.entries(mediumPresets).forEach(([mediumName, config]) => {
    if (config.signalType === selectedSignalType.label) {
      availableMediums.push(mediumName)
    }
  })
  
  return mediumDict.value.filter(dict => availableMediums.includes(dict.label))
})

// 计算属性：根据选择的传输介质过滤信号类型
const filteredSignalTypeDict = computed(() => {
  if (!queryParams.medium) {
    return signalTypeDict.value
  }
  
  const selectedMedium = mediumDict.value.find(dict => dict.value === queryParams.medium)
  if (!selectedMedium) {
    return signalTypeDict.value
  }
  
  const config = mediumPresets[selectedMedium.label]
  if (!config) {
    return signalTypeDict.value
  }
  
  // 只返回对应的信号类型
  return signalTypeDict.value.filter(dict => dict.label === config.signalType)
})

const getHistory = async () => {
  historyLoading.value = true
  try {
    const data = await IqSampleApi.getIqSamplePage(queryParams)
    historyList.value = data.list
    historyTotal.value = data.total
  } catch (error) {
    console.error("获取历史记录失败", error)
    ElMessage.error('获取采集历史失败，请检查Java后端服务是否正常。')
  } finally {
    historyLoading.value = false
  }
}

/** 搜索按钮操作 */
const handleQuery = () => {
  queryParams.pageNo = 1
  getHistory()
}

/** 重置按钮操作 */
const resetQuery = () => {
  queryFormRef.value?.resetFields()
  handleQuery()
}

const handleHistoryDelete = async (id: number) => {
  try {
    await ElMessageBox.confirm('确定要删除这条采集历史吗？', '提示', { type: 'warning' })
    await IqSampleApi.deleteIqSample(id)
    ElMessage.success('删除成功')
    await getHistory()
  } catch (error) {
    if (error !== 'cancel') {
      console.error("删除历史记录失败", error)
      ElMessage.error('删除失败，请稍后重试。')
    }
  }
}

// --- 核心逻辑 ---
const startPolling = (taskId: string) => {
  stopPolling()
  pollingInterval = window.setInterval(async () => {
    try {
      const res = await getCaptureStatus(taskId)
      captureStatus.value = res
      captureProgress.value = res.progress

      if (res.status === 'completed' || res.status === 'failed' || res.status === 'stopped') {
        stopPolling()
        isCapturing.value = false
        
        ElMessage({
          type: res.status === 'completed' ? 'success' : (res.status === 'stopped' ? 'warning' : 'error'),
          message: res.message || '任务已结束'
        })
        
        await getHistory()
      }
    } catch (error) {
      console.error('状态查询失败', error)
      stopPolling()
      isCapturing.value = false
      ElMessage.error('无法获取采集状态，请检查后端服务。')
    }
  }, 2000)
}

const stopPolling = () => {
  if (pollingInterval) {
    clearInterval(pollingInterval)
    pollingInterval = null
  }
}

const submitForm = async () => {
  if (!isConnected.value) {
    ElMessage.warning('请先连接设备！')
    return
  }
  const valid = await formRef.value.validate()
  if (!valid) return

  formLoading.value = true
  try {
    // 转换为后端需要的下划线格式
    const apiData: CaptureTaskCreateReqVO = {
      center_freq: formData.centerFrequency,
      sample_rate: formData.sampleRate,
      bandwidth: formData.bandwidth,
      duration_s: formData.durationS,
      reference_level: formData.referenceLevel,
      filename: formData.fileName,
      medium: formData.medium,
      signal_type: formData.signalType,
      signal_special_type: formData.signalSpecialType,
      signal_inject: formData.signalInject // 新增字段
    }

    const res: CaptureTaskInfo = await startCapture(apiData)
    currentCaptureId.value = res.task_id
    ElMessage.success('采集任务已启动')
    isCapturing.value = true
    captureProgress.value = 0
    captureStatus.value = { message: '采集中...', progress: 0, status: 'running' }
    startPolling(currentCaptureId.value)
  } catch (error) {
     console.error("启动采集失败", error)
     ElMessage.error('启动采集失败，请检查后端服务。')
  } finally {
    formLoading.value = false
  }
}

const stopForm = async () => {
  try {
    await ElMessageBox.confirm('确定要停止当前采集任务吗？', '提示', { type: 'warning' })
    await stopCapture(currentCaptureId.value)
    ElMessage.warning('已发送停止指令')
  } catch(error) {
     if (error !== 'cancel') {
        console.error("停止采集失败", error)
        ElMessage.error('发送停止指令失败。')
    }
  }
}

onMounted(() => {
  getHistory()
})

onUnmounted(() => {
  stopPolling()
})
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.w-full {
  width: 100%;
}
.flex { display: flex; }
.items-center { align-items: center; }
.mr-1 { margin-right: 0.25rem; }
.mr-4 { margin-right: 1rem; }
.ml-4 { margin-left: 1rem; }
.mb-4 { margin-bottom: 1rem; }
.mt-4 { margin-top: 1rem; }
.p-4 { padding: 1rem; }
.text-gray-500 { color: #6b7280; }
.text-sm { font-size: 0.875rem; }
</style>

