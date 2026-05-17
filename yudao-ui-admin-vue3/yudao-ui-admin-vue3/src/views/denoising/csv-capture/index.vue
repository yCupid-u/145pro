<template>
  <div class="p-4">
    <el-row :gutter="20">
      <!-- 左侧：采集参数配置 -->
      <el-col :span="9">
        <!-- Rigol 示波器采集表单 -->
        <el-card class="mb-4">
          <template #header>
            <div class="card-header">
              <span>Rigol 示波器采集</span>
              <div>
                <el-button type="primary" plain @click="connectDevice" :loading="connectLoading">连接设备</el-button>
                <el-button type="warning" plain @click="disconnectDevice">断开连接</el-button>
              </div>
            </div>
          </template>
          <el-form ref="rigolFormRef" :model="rigolFormData" :rules="rigolFormRules" label-width="120px" v-loading="rigolFormLoading">
            <el-form-item label="设备 IP 地址" prop="ip">
              <el-input v-model="rigolFormData.ip" placeholder="TCPIP0::192.168.1.10::INSTR" />
            </el-form-item>
            <el-form-item label="文件名" prop="filename">
              <el-input v-model="rigolFormData.filename" placeholder="请输入文件名" />
            </el-form-item>
            <el-form-item label="传输介质" prop="medium">
              <el-select
                v-model="rigolFormData.medium"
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
            <el-form-item label="信号类型" prop="signalType">
              <el-select v-model="rigolFormData.signalType" placeholder="由传输介质自动确定" class="w-full">
                <el-option
                  v-for="dict in signalTypeDict"
                  :key="dict.value"
                  :label="dict.label"
                  :value="dict.value"
                />
              </el-select>
            </el-form-item>
            <el-form-item label="信号特殊参数" prop="signalParamValue">
              <el-input v-model="rigolFormData.signalParamValue" placeholder="例如：9600 （串行线的波特率）" />
            </el-form-item>
            <el-form-item label="采集通道" prop="channel">
              <el-select v-model="rigolFormData.channel" multiple placeholder="请选择通道" class="w-full">
                <el-option label="Channel 1" :value="1" />
                <el-option label="Channel 2" :value="2" />
                <el-option label="Channel 3" :value="3" />
                <el-option label="Channel 4" :value="4" />
              </el-select>
            </el-form-item>
            <el-form-item label="采样率 (Hz)" prop="sampleRate">
              <el-input-number v-model="rigolFormData.sampleRate" placeholder="请输入采样率" class="w-full" :min="1" :step="1000000" />
            </el-form-item>
            <el-form-item label="采集深度" prop="sampleDepth">
              <el-select v-model="rigolFormData.sampleDepth" placeholder="请选择采集深度" class="w-full">
                <el-option v-for="item in rigolDepthOptions" :key="item.value" :label="item.label" :value="item.value"/>
              </el-select>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="submitRigolForm" :disabled="isCapturing">开始采集</el-button>
            </el-form-item>
          </el-form>
        </el-card>
      </el-col>

      <!-- 右侧：采集历史 -->
      <el-col :span="14">
        <el-card>
          <template #header>
            <div class="card-header">
              <span>采集历史记录</span>
              <el-button type="primary" link @click="getHistory">
                <Icon icon="ep:refresh" class="mr-5px" /> 刷新
              </el-button>
            </div>
          </template>
          <ContentWrap>
            <el-table v-loading="historyLoading" :data="historyList" height="600">
              <el-table-column label="ID" align="center" prop="id" width="80" />
              <el-table-column label="文件名" align="center" prop="fileName" show-overflow-tooltip />
              <!-- <el-table-column label="信号类型" align="center" prop="signalType" /> -->
              <el-table-column label="采样率(MHz)" align="center" prop="sampleRate" width="120">
                  <template #default="{ row }">
                    <span>{{ row.sampleRate ? (row.sampleRate / 1e6).toFixed(2) : 'N/A' }}</span>
                  </template>
              </el-table-column>
              <el-table-column label="样本长度" align="center" prop="sampleLength" width="100"/>
              <el-table-column label="采集时间" align="center" prop="createTime" width="180">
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
              :pager-count="3"
              @pagination="getHistory"
              class="mt-4"
            />
          </ContentWrap>
        </el-card>
      </el-col>
    </el-row>

    <!-- 全屏加载遮罩 -->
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
import { ref, reactive, onMounted, onUnmounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Loading } from '@element-plus/icons-vue'

// 导入 Rigol 的 API
import {
  connectRigol,
  startRigolCapture,
  getRigolCaptureStatus,
  stopRigolCapture,
  disconnectRigol,
  type RigolCaptureReq
} from '@/api/denoising/rigolCapture'

// 导入历史记录相关的 API
import { getCsvRecordsPage, deleteCsvRecord, type CsvRecordVO } from '@/api/denoising/csvCapture'
import { formatDate } from '@/utils/formatTime'
import { getDictOptions, type DictDataType } from '@/utils/dict'

defineOptions({ name: 'RigolCapture' })

// --- 全局状态 ---
const isCapturing = ref(false)
const captureStatusMessage = ref('正在采集中，请稍候...')
const isDeviceConnected = ref(false)
let pollingInterval: NodeJS.Timeout | null = null // 修改：用于存放轮询计时器

// --- Rigol 状态和表单 ---
const rigolFormRef = ref()
const rigolFormLoading = ref(false)
const connectLoading = ref(false)
const rigolFormData = reactive<any>({
  ip: 'TCPIP0::192.168.1.10::INSTR',
  filename: 'Rigol_Capture_' + new Date().getTime(),
  signalType: undefined,
  medium: undefined,
  signalParamValue: '',
  channel: [1],
  sampleRate: 250e6,
  sampleDepth: '100k',
})
const rigolFormRules = reactive({
  ip: [{ required: true, message: 'IP地址不能为空', trigger: 'blur' }],
  filename: [{ required: true, message: '文件名不能为空', trigger: 'blur' }],
  signalType: [{ required: true, message: '信号类型不能为空', trigger: 'change' }],
  medium: [{ required: true, message: '传输介质不能为空', trigger: 'change' }],
  channel: [{ required: true, message: '至少选择一个通道', trigger: 'change' }],
  sampleRate: [{ required: true, message: '采样率不能为空', trigger: 'blur' }],
  sampleDepth: [{ required: true, message: '采集深度不能为空', trigger: 'change' }],
})

// --- 参数预设 ---
const mediumDict = ref<DictDataType[]>(getDictOptions('medium_type'))
const signalTypeDict = ref<DictDataType[]>(getDictOptions('electric_type'))

const mediumPresets = {
  '串行通信线': { sampleRate: 3.125e6, signalType: '指令控制报文' },
  '网线': { sampleRate: 30.72e6, signalType: '数据报文信号' },
  '被复线': { sampleRate: 50e6, signalType: '数据报文信号' },
  '视频线缆': { sampleRate: 50e6, signalType: '视频图传信号' }
}

const handleMediumChange = (selectedValue: string) => {
  const selectedOption = mediumDict.value.find(dict => dict.value === selectedValue);
  const presetKey = selectedOption ? selectedOption.label : '';
  const config = mediumPresets[presetKey];

  if (config) {
    rigolFormData.sampleRate = config.sampleRate;
    const signalTypePreset = signalTypeDict.value.find(dict => dict.label === config.signalType);
    rigolFormData.signalType = signalTypePreset ? signalTypePreset.value : undefined;
  } else {
    rigolFormData.signalType = undefined;
  }
}

const rigolDepthOptions = ref([
  { label: '1k', value: '1k' }, { label: '10k', value: '10k' },
  { label: '100k', value: '100k' }, { label: '1M', value: '1M' },
  { label: '10M', value: '10M' }, { label: '25M', value: '25M' },
  { label: '50M', value: '50M' }, { label: '100M', value: '100M' },
  { label: '125M', value: '125M' },
])

// --- 采集历史记录 ---
const historyLoading = ref(true)
const historyList = ref<CsvRecordVO[]>([])
const historyTotal = ref(0)
const queryParams = reactive({ pageNo: 1, pageSize: 10 })

const getHistory = async () => {
  historyLoading.value = true
  try {
    const data = await getCsvRecordsPage(queryParams)
    historyList.value = data.list
    historyTotal.value = data.total
  } catch (error) {
    console.error("获取历史记录失败", error)
  } finally {
    historyLoading.value = false
  }
}

const handleHistoryDelete = async (id: number) => {
  try {
    await ElMessageBox.confirm('确定要删除这条采集历史吗？', '提示', { type: 'warning' })
    await deleteCsvRecord(id)
    ElMessage.success('删除成功')
    await getHistory()
  } catch (error) {
    if (error !== 'cancel') {
      console.error("删除历史记录失败", error)
    }
  }
}

// --- Rigol 核心逻辑 ---
const connectDevice = async () => {
  connectLoading.value = true
  try {
    await connectRigol({ ip: rigolFormData.ip })
    ElMessage.success('设备连接成功！')
    isDeviceConnected.value = true
  } catch (error) {
    console.error("连接设备失败", error)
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
        console.error("断开连接失败", error)
    }
  }
}

// 修改：停止轮询的函数
const stopPolling = () => {
  if (pollingInterval) {
    clearInterval(pollingInterval)
    pollingInterval = null
  }
}

// 修改：轮询任务状态的函数
const pollTaskStatus = (taskId: string) => {
  pollingInterval = setInterval(async () => {
    try {
      const statusRes = await getRigolCaptureStatus(taskId)
      captureStatusMessage.value = statusRes.message || '正在采集中...'

      if (statusRes.status === 'completed') {
        stopPolling()
        isCapturing.value = false
        ElMessage.success('采集成功！文件已保存，记录已更新。')
        await getHistory()
      } else if (statusRes.status === 'failed') {
        stopPolling()
        isCapturing.value = false
        ElMessage.error(`采集失败: ${statusRes.message}`)
      }
      // 如果状态是 running 或 pending，则继续轮询
    } catch (error: any) {
      console.error("轮询采集状态失败", error)
      stopPolling()
      isCapturing.value = false
      ElMessage.error('轮询采集状态失败，请检查网络或联系管理员。')
    }
  }, 2000) // 每 2 秒轮询一次
}


// 修改：提交表单的逻辑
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
    const apiData: RigolCaptureReq = {
      channel: rigolFormData.channel,
      sample_depth: rigolFormData.sampleDepth,
      sample_rate: rigolFormData.sampleRate,
      filename: rigolFormData.filename,
      signalType: rigolFormData.signalType,
      medium: rigolFormData.medium,
      signalParamValue: rigolFormData.signalParamValue,
    }
    // 1. 调用开始采集接口
    const startRes = await startRigolCapture(apiData)
    
    // 2. 拿到 taskId，开始轮询
    if (startRes && startRes.task_id) {
       captureStatusMessage.value = '任务已启动，等待设备响应...'
       pollTaskStatus(startRes.task_id)
    } else {
        throw new Error("未能获取到采集任务ID")
    }

  } catch (error: any) {
    console.error("启动 Rigol 采集失败", error)
    isCapturing.value = false // 隐藏遮罩
    ElMessage.error(`启动采集任务失败: ${error.message}`)
  }
  // 注意：这里不再有 finally 块来隐藏遮罩，因为遮罩的隐藏由轮询逻辑控制
}

// --- 生命周期 ---
onMounted(() => {
  getHistory()
})

// 修改：组件卸载时确保停止轮询，防止内存泄漏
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
.mb-4 { margin-bottom: 1rem; }
.mt-4 { margin-top: 1rem; }
.p-4 { padding: 1rem; }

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
