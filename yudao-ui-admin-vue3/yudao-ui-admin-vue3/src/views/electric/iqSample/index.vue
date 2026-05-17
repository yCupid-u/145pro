<template>
  <ContentWrap>
    <!-- 搜索工作栏 -->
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
      
      <!-- 新增的信号注入搜索条件 -->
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
    <!-- 操作栏 -->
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
    </div>

    <!-- 列表 -->
    <el-table v-loading="loading" :data="list">
      <el-table-column label="IQ样本ID" align="center" prop="id" />
      <el-table-column label="IQ样本名" align="center" prop="fileName" />
      <el-table-column label="传输介质" align="center" prop="medium" />
      <!-- <el-table-column label="信号类型" align="center" prop="signalType" v-show="false" /> -->
      <!-- <el-table-column label="信号特有字段" align="center" prop="signalSpecialType" /> -->
      <el-table-column label="中心频率(Hz)" align="center" prop="centerFrequency" />
      <el-table-column label="带宽(Hz)" align="center" prop="bandwidth" />
      <!-- 更新的信号注入列，使用模板来确保数据正确显示 -->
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
          <!-- 【确认】按钮样式已与参考页面对齐 -->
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

  <!-- 弹窗组件 -->
  <IqSampleForm ref="formRef" @success="getList" />
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, computed } from 'vue'
import { dateFormatter } from '@/utils/formatTime'
import download from '@/utils/download'
import { getDictOptions, DictDataType } from '@/utils/dict'
import { IqSampleApi, IqSampleVO } from '@/api/electric/iqSample'
import IqSampleForm from './IqSampleForm.vue'

defineOptions({ name: 'IqSampleManagement' })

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
  signalInject: undefined as string | undefined, // 新增的信号注入字段
  createTime: []
})
const queryFormRef = ref()
const exportLoading = ref(false)
const formRef = ref()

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
    const data = await IqSampleApi.getIqSamplePage(queryParams);
    list.value = data.list;
    total.value = data.total;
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
  handleQuery()
}

/** 传输介质变化处理 */
const handleMediumChange = (selectedValue: string) => {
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
  
  console.log('选择的信号类型:', selectedSignalType.label)
  console.log('所有传输介质选项:', mediumDict.value.map(d => d.label))
  
  // 查找对应的传输介质
  const matchingMedium = Object.entries(mediumPresets).find(([_, config]) => {
    console.log('检查配置:', config.signalType, '是否等于', selectedSignalType.label)
    return config.signalType === selectedSignalType.label
  })
  
  console.log('找到的匹配介质:', matchingMedium)
  
  if (matchingMedium) {
    const [mediumName] = matchingMedium
    const mediumOption = mediumDict.value.find(dict => dict.label === mediumName)
    
    console.log('介质名称:', mediumName, '找到的选项:', mediumOption)
    
    if (mediumOption) {
      queryParams.medium = String(mediumOption.value)
      console.log('设置传输介质为:', queryParams.medium)
    } else {
      console.log('传输介质字典中没有找到:', mediumName)
      // 尝试模糊匹配或者查找相似的名称
      const similarMedium = mediumDict.value.find(dict => 
        dict.label.includes('vga') || 
        dict.label.includes('VGA') || 
        dict.label.includes('视频') ||
        dict.label.includes('图传')
      )
      console.log('尝试查找相似的传输介质:', similarMedium)
      if (similarMedium) {
        queryParams.medium = String(similarMedium.value)
        console.log('使用相似的传输介质:', queryParams.medium)
      }
    }
  } else {
    // 如果没有找到匹配的传输介质，清空
    console.log('未找到匹配的传输介质')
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

/** 初始化 **/
onMounted(() => {
  getList()
})
</script>
