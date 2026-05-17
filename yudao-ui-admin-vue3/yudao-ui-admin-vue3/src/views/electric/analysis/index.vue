<template>
  <ContentWrap>
    <el-form
      class="-mb-15px"
      :model="queryParams"
      ref="queryFormRef"
      :inline="true"
      label-width="88px"
    >
      <el-form-item label="IQ样本名" prop="fileName">
        <el-input
          v-model="queryParams.fileName"
          placeholder="请输入IQ样本名"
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
      <el-form-item label="信号类型" prop="signalType">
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
      </el-form-item>
      <el-form-item label="特殊字段" prop="signalSpecialType">
        <el-select
          v-model="queryParams.signalSpecialType"
          placeholder="请先选择传输介质"
          clearable
          class="!w-240px"
        >
          <el-option
            v-for="option in currentSignalSpecialTypeOptions"
            :key="option"
            :label="option"
            :value="option"
          />
        </el-select>
      </el-form-item>
      <el-form-item label="采样时间" prop="createTime">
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
      
      <el-form-item label="信号注入" prop="signalInject">
        <el-select v-model="queryParams.signalInject" placeholder="请选择是否注入信号" class="!w-240px" clearable>
          <el-option label="无" value="无" />
          <el-option label="注入电磁背景信号" value="注入电磁背景信号" />
        </el-select>
      </el-form-item>

      <el-form-item>
        <el-button @click="handleQuery"><Icon icon="ep:search" class="mr-5px" /> 搜索</el-button>
        <el-button @click="resetQuery"><Icon icon="ep:refresh" class="mr-5px" /> 重置</el-button>
      </el-form-item>
    </el-form>
  </ContentWrap>


  <ContentWrap>
    <div class="mb-10px">
      <el-button
        type="primary"
        plain
        @click="openForm('create')"
        v-hasPermi="['electric:iq-sample:create']"
      >
        <Icon icon="ep:plus" class="mr-5px" /> 新增
      </el-button>
      <el-button
        type="success"
        plain
        @click="handleExport"
        :loading="exportLoading"
        v-hasPermi="['electric:iq-sample:export']"
      >
        <Icon icon="ep:download" class="mr-5px" /> 导出
      </el-button>
      <el-button
        type="danger"
        plain
        @click="handleIntelligentAnalysis"
        :disabled="selectedIds.length === 0"
        :loading="analysisLoading"
        v-hasPermi="['electric:iq-sample:classify']"
      >
        <Icon icon="ant-design:robot-filled" class="mr-5px" /> 智能识别
      </el-button>
      <span v-if="selectedIds.length === 0" class="ml-10px text-gray-400 text-xs">
        请在下方表格中勾选样本后进行分析
      </span>
      <span v-else class="ml-10px text-blue-500 text-sm font-medium">
        已选择 {{ selectedIds.length }} 个样本 (跨页保持)
        <el-button 
          type="primary" 
          link 
          size="small" 
          @click="clearAllSelection"
          class="ml-5px"
        >
          清空选择
        </el-button>
      </span>
    </div>

    <div v-if="analysisProgress.show" class="mb-15px">
      <el-card shadow="hover" class="analysis-progress-card">
        <div class="progress-header">
          <Icon icon="ant-design:loading-outlined" class="rotating-icon mr-5px" />
          <span>智能分析进行中...</span>
          <span class="ml-10px text-gray-500 text-sm">({{ selectedIds.length }} 个样本)</span>
        </div>
        <el-progress 
          :percentage="analysisProgress.percentage" 
          :status="analysisProgress.status"
          :stroke-width="6"
          class="mt-10px"
        />
        <div class="progress-info mt-10px">
          <span class="text-sm text-gray-600">{{ analysisProgress.message }}</span>
          <span class="text-xs text-gray-400">用时: {{ formatElapsedTime(analysisProgress.elapsedTime) }}</span>
        </div>
        <div v-if="analysisProgress.currentFile > 0" class="file-progress mt-5px">
          <span class="text-xs text-gray-500">
            处理进度: {{ analysisProgress.currentFile }}/{{ analysisProgress.totalFiles }} 个文件
          </span>
          <span v-if="analysisProgress.currentSlice > 0" class="ml-10px text-xs text-gray-500">
            当前切片: {{ analysisProgress.currentSlice }}/{{ analysisProgress.totalSlices }}
          </span>
        </div>
      </el-card>
    </div>

    <el-table
      ref="tableRef"
      v-loading="loading"
      :data="list"
      @selection-change="handleSelectionChange"
      row-key="id"
      max-height="580"
    >
      <el-table-column type="selection" width="55" align="center" reserve-selection />
      <el-table-column label="IQ样本ID" align="center" prop="id" />
      <el-table-column label="文件名" align="center" prop="fileName" />
      <el-table-column label="传输介质" align="center" prop="medium" />
      <!-- <el-table-column label="信号类型" align="center" prop="signalType" /> -->
      <!-- <el-table-column label="特殊字段" align="center" prop="signalSpecialType" /> -->
      <!-- <el-table-column label="采样率(Hz)" align="center" prop="sampleRate" />
      <el-table-column label="中心频率(Hz)" align="center" prop="centerFrequency" />
      <el-table-column label="带宽(Hz)" align="center" prop="bandwidth" /> -->
       <el-table-column label="信号注入" align="center" prop="signalInject"/>
      <el-table-column
        label="采集时间"
        align="center"
        prop="createTime"
        :formatter="dateFormatter"
        width="180px"
      />
      <el-table-column label="操作" align="center" min-width="180px">
        <template #default="scope">
          <el-button
            link
            type="primary"
            @click="openForm('update', scope.row.id)"
            v-hasPermi="['electric:iq-sample:update']"
          >
            编辑
          </el-button>
          <el-button
            link
            type="danger"
            @click="handleDelete(scope.row.id)"
            v-hasPermi="['electric:iq-sample:delete']"
          >
            删除
          </el-button>
        </template>
      </el-table-column>
    </el-table>
    <Pagination
      :total="total"
      v-model:page="queryParams.pageNo"
      v-model:limit="queryParams.pageSize"
      @pagination="getList"
    />
  </ContentWrap>

  <IqSampleForm ref="formRef" @success="getList" />
  <ClassificationResultDialog ref="resultDialogRef" />
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, computed, onBeforeUnmount, nextTick } from 'vue'
import { dateFormatter } from '@/utils/formatTime'
import download from '@/utils/download'
import { getDictOptions, DictDataType } from '@/utils/dict'
import { IqSampleApi, IqSampleVO } from '@/api/electric/iqSample'
import IqSampleForm from '@/views/electric/iqSample/IqSampleForm.vue'
import ClassificationResultDialog from './ClassificationResultDialog.vue'
import request from '@/config/axios'

// 扩展响应类型以支持 taskId
interface ExtendedTwoLayerClassificationResultVO {
  taskId?: string
  layer1Results?: any[]
}

defineOptions({ name: 'IqAnalysis' })

const message = useMessage()
const { t } = useI18n()

const loading = ref(true)
const list = ref<IqSampleVO[]>([])
const total = ref(0)
const queryParams = reactive({
  pageNo: 1,
  pageSize: 10,
  fileName: undefined as string | undefined,
  medium: undefined as string | undefined,
  signalType: undefined as string | undefined,
  signalSpecialType: undefined as string | undefined,
  signalInject: undefined as string | undefined,
  createTime: []
})
const queryFormRef = ref()
const exportLoading = ref(false)
const formRef = ref()
const tableRef = ref() // 用于引用 el-table

const selectedIds = ref<number[]>([])
const selectedRows = ref<IqSampleVO[]>([]) // 存储所有选中的行
const analysisLoading = ref(false)
const resultDialogRef = ref()

// 进度条相关变量
const analysisProgress = ref({
  show: false,
  percentage: 0,
  status: 'active' as 'active' | 'success' | 'exception',
  message: '准备分析...',
  elapsedTime: 0,
  currentFile: 0,
  totalFiles: 0,
  currentSlice: 0,
  totalSlices: 0
})

// 当前轮询定时器
let progressPolling: NodeJS.Timeout | null = null

// 格式化耗时显示
const formatElapsedTime = (seconds: number): string => {
  const mins = Math.floor(seconds / 60)
  const secs = seconds % 60
  return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`
}

// 重置进度状态
const resetProgress = () => {
  analysisProgress.value = {
    show: false,
    percentage: 0,
    status: 'active',
    message: '准备分析...',
    elapsedTime: 0,
    currentFile: 0,
    totalFiles: 0,
    currentSlice: 0,
    totalSlices: 0
  }
  
  // 清理轮询
  if (progressPolling) {
    clearInterval(progressPolling)
    progressPolling = null
  }
}

// 开始轮询进度
const startProgressPolling = (taskId: string) => {
  const pollProgress = async () => {
    try {
      // 调用后端进度查询接口
      const progressResponse = await request.get({ 
        url: `/electric/classification/progress/${taskId}` 
      })
      
      // 更新进度状态
      analysisProgress.value.percentage = progressResponse.percentage || 0
      analysisProgress.value.message = progressResponse.message || '处理中...'
      analysisProgress.value.elapsedTime = progressResponse.elapsedTime || 0
      analysisProgress.value.currentFile = progressResponse.currentFile || 0
      analysisProgress.value.totalFiles = progressResponse.totalFiles || 0
      analysisProgress.value.currentSlice = progressResponse.currentSlice || 0
      analysisProgress.value.totalSlices = progressResponse.totalSlices || 0
      
      if (progressResponse.status === 'COMPLETED') {
        // 任务完成，获取结果
        analysisProgress.value.status = 'success'
        analysisProgress.value.percentage = 100
        
        try {
          // 获取分析结果
          const resultsResponse = await request.get({ 
            url: `/electric/classification/results/${taskId}` 
          })
          
          if (resultsResponse && resultsResponse.layer1Results) {
            // 处理结果数据，添加medium信息
            const idToMediumMap = new Map<number, string>()
            selectedRows.value.forEach(item => {
              idToMediumMap.set(item.id, item.medium)
            })

            console.log('智能分析结果映射:', {
              selectedSamples: selectedRows.value.map(s => ({ id: s.id, medium: s.medium })),
              resultItems: resultsResponse.layer1Results.map(r => ({ id: r.id, fileName: r.fileName }))
            })

            // 添加medium信息
            resultsResponse.layer1Results.forEach(item => {
              item.medium = idToMediumMap.get(item.id) || '未知'
              if (!idToMediumMap.has(item.id)) {
                console.warn(`样本 ID ${item.id} 未找到对应的 medium 信息，设置为'未知'`)
              }
            })
            
            // 延迟显示成功状态后打开结果对话框
            setTimeout(() => {
              resultDialogRef.value.open(resultsResponse)
              // 清空所有选择状态
              selectedRows.value = []
              selectedIds.value = []
              tableRef.value?.clearSelection()
              resetProgress()
            }, 1000)
          }
        } catch (error) {
          console.error('获取分析结果失败:', error)
          message.error('获取分析结果失败')
          resetProgress()
        }
        
        // 停止轮询
        if (progressPolling) {
          clearInterval(progressPolling)
          progressPolling = null
        }
        
      } else if (progressResponse.status === 'ERROR') {
        // 任务失败
        analysisProgress.value.status = 'exception'
        message.error(progressResponse.message || '分析失败')
        
        // 停止轮询，3秒后隐藏进度条
        if (progressPolling) {
          clearInterval(progressPolling)
          progressPolling = null
        }
        setTimeout(() => {
          resetProgress()
        }, 3000)
      }
      
    } catch (e) {
      console.error('查询进度失败:', e)
      // 继续轮询，但显示错误信息
      analysisProgress.value.message = '查询进度失败，继续重试...'
    }
  }
  
  // 立即执行一次，然后每秒轮询
  pollProgress()
  progressPolling = setInterval(pollProgress, 1000)
}

const mediumDict = ref<DictDataType[]>(getDictOptions('medium_type'))
const signalTypeDict = ref<DictDataType[]>(getDictOptions('electric_type'))

// 传输介质和信号类型的预设配置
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

/** 查询列表 */
const getList = async () => {
  loading.value = true
  try {
    const data = await IqSampleApi.getIqSamplePage(queryParams)
    list.value = data.list
    total.value = data.total
    
    // 延迟恢复表格选择状态，确保 el-table 已经渲染完成
    await nextTick()
    restoreTableSelection()
  } finally {
    loading.value = false
  }
}

/** 恢复表格选择状态 */
const restoreTableSelection = () => {
  if (!tableRef.value) return
  
  if (selectedIds.value.length === 0) {
    return
  }
  
  // 先清除当前页面的所有选择状态，然后重新设置
  tableRef.value.clearSelection()
  
  // 使用 nextTick 确保清除操作完成后再设置选择状态
  nextTick(() => {
    // 遍历当前页的数据，如果在选中列表中，则设置为选中状态
    list.value.forEach(row => {
      if (selectedIds.value.includes(row.id)) {
        tableRef.value.toggleRowSelection(row, true)
      }
    })
  })
}

/** 搜索按钮操作 */
const handleQuery = () => {
  queryParams.pageNo = 1
  getList()
}

/** 重置按钮操作 */
const resetQuery = () => {
  queryFormRef.value.resetFields()
  // 重置时清空所有选择状态
  selectedRows.value = []
  selectedIds.value = []
  tableRef.value?.clearSelection()
  handleQuery()
}

/** 清空所有选择 */
const clearAllSelection = () => {
  selectedRows.value = []
  selectedIds.value = []
  tableRef.value?.clearSelection()
}

/** 传输介质变化处理 */
const handleMediumChange = (selectedValue: string) => {
  if (!selectedValue) {
    queryParams.signalType = undefined
    queryParams.signalSpecialType = undefined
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
  
  // 新增：根据选择的传输介质自动填充信号特有字段
  const specialTypeOptions = signalSpecialTypeOptions[presetKey]
  if (specialTypeOptions && specialTypeOptions.length > 0) {
    queryParams.signalSpecialType = specialTypeOptions[0] // 默认选择第一个选项
  } else {
    queryParams.signalSpecialType = undefined // 如果没有对应的选项，则清空
  }
}

/** 信号类型变化处理 */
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

/** 添加/修改操作 */
const openForm = (type: string, id?: number) => {
  formRef.value.open(type, id)
}

/** 删除按钮操作 */
const handleDelete = async (id: number) => {
  try {
    await message.delConfirm()
    await IqSampleApi.deleteIqSample(id)
    message.success(t('common.delSuccess'))
    await getList()
  } catch {}
}

/** 导出按钮操作 */
const handleExport = async () => {
  try {
    await message.exportConfirm()
    exportLoading.value = true
    const data = await IqSampleApi.exportIqSample(queryParams)
    download.excel(data, 'IQ样本.xls')
  } catch {} finally {
    exportLoading.value = false
  }
}

/** 处理表格勾选变化的函数 */
const handleSelectionChange = (selection: IqSampleVO[]) => {
  // el-table 的 selection-change 事件在开启 reserve-selection 后，只返回当前页的选中行
  // 所以需要手动维护一个完整的选中列表
  const currentPageIds = list.value.map(item => item.id)
  
  // 保留其他页面的选中项（确保包含完整信息）
  const otherPageSelection = selectedRows.value.filter(row => !currentPageIds.includes(row.id))
  
  // 合并其他页面的选中项和当前页面的选中项
  // 当前页面的 selection 来自 list.value，包含完整信息
  selectedRows.value = [...otherPageSelection, ...selection]
  selectedIds.value = selectedRows.value.map(row => row.id)
  
  console.log('选择状态更新:', {
    当前页面选中: selection.map(s => ({ id: s.id, medium: s.medium })),
    其他页面选中: otherPageSelection.map(s => ({ id: s.id, medium: s.medium })),
    总选中数量: selectedIds.value.length
  })
}

/** 获取选中样本的完整信息 */
const getSelectedSamplesInfo = async (): Promise<IqSampleVO[]> => {
  if (selectedIds.value.length === 0) return []
  
  try {
    const allSelectedSamples: IqSampleVO[] = []
    
    // 遍历所有选中的ID，获取完整信息
    for (const id of selectedIds.value) {
      let found = false
      
      // 先从当前页查找
      const currentPageSample = list.value.find(item => item.id === id)
      if (currentPageSample) {
        allSelectedSamples.push(currentPageSample)
        found = true
        continue
      }
      
      // 从selectedRows中查找（可能不完整，但先尝试）
      const selectedRowSample = selectedRows.value.find(item => item.id === id)
      if (selectedRowSample && selectedRowSample.medium) {
        allSelectedSamples.push(selectedRowSample)
        found = true
        continue
      }
      
      // 如果都找不到，通过API单独获取
      if (!found) {
        try {
          const sampleDetail = await IqSampleApi.getIqSample(id)
          if (sampleDetail) {
            allSelectedSamples.push(sampleDetail)
          }
        } catch (error) {
          console.warn(`无法获取样本 ID ${id} 的详细信息:`, error)
          // 如果API获取失败，使用selectedRows中的数据（即使可能不完整）
          if (selectedRowSample) {
            allSelectedSamples.push(selectedRowSample)
          }
        }
      }
    }
    
    return allSelectedSamples
  } catch (error) {
    console.error('获取选中样本信息失败:', error)
    return selectedRows.value // 降级方案
  }
}

/** 第一层智能分析操作 */
const handleIntelligentAnalysis = async () => {
  if (selectedIds.value.length === 0) {
    message.warning('请至少选择一个IQ样本进行分析！')
    return
  }
  
  try {
    await message.confirm(`确定要对选中的 ${selectedIds.value.length} 个样本进行第一层分析吗？`)
    
    // 获取选中样本的完整信息，并更新 selectedRows
    console.log('正在获取选中样本的完整信息...')
    selectedRows.value = await getSelectedSamplesInfo()
    console.log('获取到的完整样本信息:', selectedRows.value.map(s => ({ id: s.id, medium: s.medium, fileName: s.fileName })))
    
    // 重置并显示进度条
    resetProgress()
    analysisProgress.value.show = true
    analysisProgress.value.totalFiles = selectedIds.value.length
    analysisLoading.value = true
    
    // 调用分析API获取task_id
    const startResponse = await IqSampleApi.classifyLayer1(selectedIds.value) as ExtendedTwoLayerClassificationResultVO
    
    if (startResponse.taskId) {
      // 开始真实的进度轮询
      startProgressPolling(startResponse.taskId)
      analysisProgress.value.message = '任务已启动，正在处理...'
    } else if (startResponse.layer1Results) {
      // 兼容旧版本同步返回
      // 创建ID -> medium映射表
      const idToMediumMap = new Map<number, string>()
      selectedRows.value.forEach(item => {
        idToMediumMap.set(item.id, item.medium)
      })

      // 添加medium信息
      startResponse.layer1Results.forEach(item => {
        item.medium = idToMediumMap.get(item.id) || '未知'
      })
      
      // 显示完成状态
      analysisProgress.value.status = 'success'
      analysisProgress.value.percentage = 100
      analysisProgress.value.message = `分析完成！共处理 ${selectedIds.value.length} 个样本`
      
      setTimeout(() => {
        resultDialogRef.value.open(startResponse)
        // 清空所有选择状态
        selectedRows.value = []
        selectedIds.value = []
        tableRef.value?.clearSelection()
        resetProgress()
      }, 1000)
    } else {
      throw new Error('API返回格式不正确')
    }
    
  } catch (e) {
    console.error("智能分析失败", e)
    analysisProgress.value.status = 'exception'
    analysisProgress.value.message = '分析失败，请重试'
    message.error("智能分析失败，请查看控制台日志")
    
    setTimeout(() => {
      resetProgress()
    }, 3000)
  } finally {
    analysisLoading.value = false
  }
}

/** 初始化 **/
onMounted(() => {
  getList()
})

// 组件销毁时清理资源
onBeforeUnmount(() => {
  resetProgress()
})
</script>

<style scoped>
.analysis-progress-card {
  border: 1px solid #409eff;
  background: linear-gradient(135deg, #f0f9ff 0%, #e0f2fe 100%);
}

.progress-header {
  display: flex;
  align-items: center;
  font-weight: 600;
  color: #409eff;
  font-size: 14px;
}

.rotating-icon {
  animation: rotate 2s linear infinite;
}

@keyframes rotate {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

.progress-info {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.file-progress {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-top: 5px;
  border-top: 1px solid #e4e7ed;
}

:deep(.el-progress-bar__outer) {
  background-color: #e1f5fe;
}

:deep(.el-progress-bar__inner) {
  background: linear-gradient(90deg, #409eff 0%, #67c23a 100%);
}
</style>