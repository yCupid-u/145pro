<!-- 文件: src/views/denoising/csvrecords/index.vue -->
<!-- 说明: CSV 记录管理的核心列表页面。分析功能已移至独立的分析页面。 -->
<template>
  <ContentWrap>
    <!-- 搜索表单 -->
    <el-form
      class="-mb-15px"
      :model="queryParams"
      ref="queryFormRef"
      :inline="true"
      label-width="110px"
    >
      <el-form-item label="原始CSV文件名" prop="fileName">
        <el-input
          v-model="queryParams.fileName"
          placeholder="请输入原始CSV文件名"
          clearable
          @keyup.enter="handleQuery"
          class="!w-240px"
        />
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
      <el-form-item label="信号特有字段" prop="signalSpecialType">
        <el-input
          v-model="queryParams.signalSpecialType"
          placeholder="请输入信号特有字段"
          clearable
          @keyup.enter="handleQuery"
          class="!w-240px"
        />
      </el-form-item>
      <el-form-item label="采集时间" prop="createTime">
        <el-date-picker
          v-model="queryParams.createTime"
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
        <el-button @click="handleQuery"><Icon icon="ep:search" class="mr-5px" /> 搜索</el-button>
        <el-button @click="resetQuery"><Icon icon="ep:refresh" class="mr-5px" /> 重置</el-button>
      </el-form-item>
    </el-form>
  </ContentWrap>

  <!-- 操作按钮区域 -->
  <ContentWrap>
    <el-row :gutter="10" class="mb8">
      <el-col :span="1.5">
        <el-button
          type="primary"
          plain
          @click="openForm('create')"
          v-hasPermi="['denoising:csv-records:create']"
        >
          <Icon icon="ep:plus" class="mr-5px" /> 新增
        </el-button>
      </el-col>
      <el-col :span="1.5">
        <el-button
          type="success"
          plain
          @click="handleAnalyze"
          :disabled="selectedRecords.length !== 1"
          v-hasPermi="['denoising:hotlines:analyze']"
        >
          <Icon icon="ep:magic-stick" class="mr-5px" /> 开始分析 ({{ selectedRecords.length }})
        </el-button>
      </el-col>
      <el-col :span="1.5">
        <el-button
          type="warning"
          plain
          @click="handleExport"
          v-hasPermi="['denoising:csv-records:export']"
        >
          <Icon icon="ep:download" class="mr-5px" /> 导出
        </el-button>
      </el-col>
    </el-row>

    <!-- 数据列表 -->
    <el-table
      v-loading="loading"
      :data="list"
      :stripe="true"
      :show-overflow-tooltip="true"
      @selection-change="handleSelectionChange"
    >
      <el-table-column type="selection" width="55" />
      <el-table-column label="文件ID" align="center" prop="id" />
      <el-table-column label="实信号文件名" align="center" prop="fileName" width="180"/>
      <el-table-column label="实信号文件路径" align="center" prop="csvFilePath" width="250" />
      <!-- <el-table-column label="信号类型" align="center" prop="signalType" /> -->
      <el-table-column label="传输介质" align="center" prop="medium" />
      <!-- <el-table-column label="信号特有字段" align="center" prop="signalSpecialType" /> -->
      <!-- <el-table-column label="采样率 (Hz)" align="center" prop="sampleRate" v-show="false"/> -->
      <el-table-column
        label="采集时间"
        align="center"
        prop="createTime"
        :formatter="dateFormatter"
        width="180px"
      />
      <el-table-column label="操作" align="center" min-width="120px">
        <template #default="scope">
          <el-button
            link
            type="primary"
            @click="openForm('update', scope.row.id)"
            v-hasPermi="['denoising:csv-records:update']"
          >
            编辑
          </el-button>
          <el-button
            link
            type="danger"
            @click="handleDelete(scope.row.id)"
            v-hasPermi="['denoising:csv-records:delete']"
          >
            删除
          </el-button>
        </template>
      </el-table-column>
    </el-table>
    <!-- 分页组件 -->
    <Pagination
      :total="total"
      v-model:page="queryParams.pageNo"
      v-model:limit="queryParams.pageSize"
      @pagination="getList"
    />
  </ContentWrap>

  <!-- 表单弹窗 (用于新增/编辑) -->
  <CsvRecordsForm ref="formRef" @success="getList" />
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { useMessage } from '@/hooks/web/useMessage'
import { useI18n } from '@/hooks/web/useI18n'
import { dateFormatter } from '@/utils/formatTime'
import { getDictOptions, DictDataType } from '@/utils/dict'
import { CsvRecordsApi, CsvRecordsVO } from '@/api/denoising/csvrecords'
import download from '@/utils/download'

// 引入表单组件
import CsvRecordsForm from './CsvRecordsForm.vue'

defineOptions({ name: 'CsvRecords' })

const message = useMessage()
const { t } = useI18n()
const router = useRouter() // 获取路由实例，用于页面跳转

const loading = ref(true) // 列表加载状态
const list = ref<CsvRecordsVO[]>([]) // 列表数据
const total = ref(0) // 总条数
const queryParams = reactive({
  pageNo: 1,
  pageSize: 10,
  fileName: undefined as string | undefined,
  signalType: undefined as string | undefined,
  medium: undefined as string | undefined,
  signalSpecialType: undefined as string | undefined,
  createTime: [] as any[]
})
const queryFormRef = ref() // 搜索表单的引用
const selectedRecords = ref<CsvRecordsVO[]>([]) // 存储表格中选中的记录

// 获取字典数据
const mediumDict = ref<DictDataType[]>(getDictOptions('medium_type'))
const signalTypeDict = ref<DictDataType[]>(getDictOptions('electric_type'))
const signalSpecialTypeDict = ref<DictDataType[]>(getDictOptions('signal_special_type'))

// 传输介质预设配置
const mediumPresets = {
  '串行通信线': {
    signalType: '指令控制报文',
    signalSpecialType: ['波特率', '码元']
  },
  '网线': {
    signalType: '数据报文信号',
    signalSpecialType: ['协议类型']
  },
  '被复线': {
    signalType: '数据报文信号',
    signalSpecialType: ['调制样式']
  },
  '视频线缆': {
    signalType: '视频图传信号',
    signalSpecialType: ['分辨率', '刷新率']
  }
}

// 计算属性：根据选择过滤传输介质
const filteredMediumDict = computed(() => {
  let availableMediums: string[] = []
  if (queryParams.signalType) {
    const selectedSignalType = signalTypeDict.value.find(dict => dict.value === queryParams.signalType)?.label
    Object.entries(mediumPresets).forEach(([mediumName, config]) => {
      if (config.signalType === selectedSignalType) {
        availableMediums.push(mediumName)
      }
    })
  } else {
    availableMediums = mediumDict.value.map(d => d.label)
  }

  if (queryParams.signalSpecialType) {
    const selectedSpecialType = signalSpecialTypeDict.value.find(dict => dict.value === queryParams.signalSpecialType)?.label
    availableMediums = availableMediums.filter(mediumName => {
      const config = mediumPresets[mediumName]
      return config && config.signalSpecialType.includes(selectedSpecialType)
    })
  }
  
  return mediumDict.value.filter(dict => availableMediums.includes(dict.label))
})

// 计算属性：根据选择过滤信号类型
const filteredSignalTypeDict = computed(() => {
  if (queryParams.medium) {
    const selectedMedium = mediumDict.value.find(dict => dict.value === queryParams.medium)?.label
    const config = mediumPresets[selectedMedium]
    if (config) {
      return signalTypeDict.value.filter(dict => dict.label === config.signalType)
    }
  }
  return signalTypeDict.value
})

// 计算属性：根据选择过滤信号特有字段
const filteredSignalSpecialTypeDict = computed(() => {
  let availableSpecialTypes: string[] = []
  if (queryParams.medium) {
    const selectedMedium = mediumDict.value.find(dict => dict.value === queryParams.medium)?.label
    const config = mediumPresets[selectedMedium]
    if (config) {
      availableSpecialTypes = config.signalSpecialType
    }
  } else {
    // 如果没有选择传输介质，则显示所有可能的特有字段
    Object.values(mediumPresets).forEach(config => {
      availableSpecialTypes.push(...config.signalSpecialType)
    });
    // 去重
    availableSpecialTypes = [...new Set(availableSpecialTypes)]
  }
  return signalSpecialTypeDict.value.filter(dict => availableSpecialTypes.includes(dict.label))
})

/** 信号类型变化处理 */
const handleSignalTypeChange = (selectedValue: string) => {
  queryParams.medium = undefined
  queryParams.signalSpecialType = undefined
  if (selectedValue) {
    const selectedSignalType = signalTypeDict.value.find(dict => dict.value === selectedValue)?.label
    const matchingMedium = Object.entries(mediumPresets).find(([_, config]) => config.signalType === selectedSignalType)
    if (matchingMedium) {
      const [mediumName] = matchingMedium
      const mediumOption = mediumDict.value.find(dict => dict.label === mediumName)
      if (mediumOption) {
        queryParams.medium = String(mediumOption.value)
        // 自动选择后，可能需要进一步触发介质变化的逻辑
        handleMediumChange(queryParams.medium)
      }
    }
  }
}

/** 传输介质变化处理 */
const handleMediumChange = (selectedValue: string) => {
  queryParams.signalSpecialType = undefined
  if (selectedValue) {
    const selectedMedium = mediumDict.value.find(dict => dict.value === selectedValue)?.label
    const config = mediumPresets[selectedMedium]
    if (config) {
      const signalTypeOption = signalTypeDict.value.find(dict => dict.label === config.signalType)
      if (signalTypeOption) {
        queryParams.signalType = String(signalTypeOption.value)
      }
    }
  } else {
     queryParams.signalType = undefined
  }
}

/** 信号特有字段变化处理 */
const handleSignalSpecialTypeChange = (selectedValue: string) => {
    if (!selectedValue) return

    const selectedSpecialType = signalSpecialTypeDict.value.find(dict => dict.value === selectedValue)?.label
    
    // 查找包含此特有字段的传输介质
    const matchingMediumName = Object.keys(mediumPresets).find(mediumName => 
        mediumPresets[mediumName].signalSpecialType.includes(selectedSpecialType)
    )

    if (matchingMediumName) {
        const mediumOption = mediumDict.value.find(dict => dict.label === matchingMediumName)
        if (mediumOption) {
            queryParams.medium = String(mediumOption.value)
            handleMediumChange(queryParams.medium) // 触发介质和信号类型的联动更新
        }
    }
}


/** 查询列表 */
const getList = async () => {
  loading.value = true
  try {
    const data = await CsvRecordsApi.getCsvRecordsPage(queryParams)
    list.value = data.list
    total.value = data.total
  } finally {
    loading.value = false
  }
}

/** 搜索按钮操作 */
const handleQuery = () => {
  queryParams.pageNo = 1
  getList()
}

/** 重置按钮操作 */
const resetQuery = () => {
  queryFormRef.value.resetFields()
  // 手动重置计算属性可能依赖的字段
  queryParams.signalType = undefined
  queryParams.medium = undefined
  queryParams.signalSpecialType = undefined
  handleQuery()
}

/** 表格多选变化处理 */
const handleSelectionChange = (selection: CsvRecordsVO[]) => {
  selectedRecords.value = selection
}

/** "开始分析"按钮操作 */
const handleAnalyze = () => {
  if (selectedRecords.value.length !== 1) {
    message.warning('请选择一个文件记录进行分析。')
    return
  }
  const recordId = selectedRecords.value[0].id
  // 跳转到新的分析页面，并通过路由参数传递记录ID
  router.push({ name: 'DenoisingAnalysis', params: { id: recordId } })
}

/** 导出按钮操作 */
const handleExport = async () => {
  try {
    await message.confirm('是否确认导出所有数据项?')
    loading.value = true
    
    // 处理导出参数
    const exportParams: any = { ...queryParams }
    
    if (queryParams.createTime && queryParams.createTime.length === 2) {
      exportParams.createTime = [
        queryParams.createTime[0],
        queryParams.createTime[1]
      ]
    }
    
    // 调用后端导出接口
    const response = await CsvRecordsApi.exportCsvRecords(exportParams)
    download.excel(response, 'CSV文件记录.xls')
  } catch(e) {
    if (e === 'cancel') {
        message.info('已取消导出')
    } else {
        console.error('导出失败:', e)
        message.error('导出失败，请重试！')
    }
  } finally {
    loading.value = false
  }
}

// ================= CRUD 相关 =================
const formRef = ref()

/** 打开新增/编辑弹窗 */
const openForm = (type: string, id?: number) => {
  formRef.value.open(type, id)
}

/** 删除按钮操作 */
const handleDelete = async (id: number) => {
  try {
    await message.delConfirm()
    await CsvRecordsApi.deleteCsvRecords(id)
    message.success(t('common.delSuccess'))
    await getList()
  } catch {}
}

/** 初始化：组件挂载后加载列表数据 */
onMounted(() => {
  getList()
})
</script>
