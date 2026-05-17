<template>
  <Dialog :title="dialogTitle" v-model="dialogVisible">
    <el-form
      ref="formRef"
      :model="formData"
      :rules="formRules"
      label-width="200px"
      v-loading="formLoading"
    >
      <el-form-item label="原始CSV文件名" prop="fileName">
        <el-input v-model="formData.fileName" placeholder="请输入原始CSV文件名" />
      </el-form-item>
      <el-form-item label="CSV文件的完整存储路径" prop="csvFilePath">
        <el-input v-model="formData.csvFilePath" placeholder="请输入CSV文件的完整存储路径" />
      </el-form-item>
      <el-form-item label="信号类型" prop="signalType">
        <el-select
          v-model="formData.signalType"
          placeholder="请选择信号类型"
          clearable
          class="w-full"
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
          v-model="formData.medium"
          placeholder="请选择传输介质"
          clearable
          class="w-full"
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
        <el-select
          v-model="formData.signalSpecialType"
          placeholder="请选择信号特有字段"
          clearable
          class="w-full"
          @change="handleSignalSpecialTypeChange"
        >
          <el-option
            v-for="dict in filteredSignalSpecialTypeDict"
            :key="dict.value"
            :label="dict.label"
            :value="dict.value"
          />
        </el-select>
      </el-form-item>
      <el-form-item label="采样率 (Hz)" prop="sampleRate">
        <el-input v-model="formData.sampleRate" placeholder="请输入采样率 (Hz)" />
      </el-form-item>
      <el-form-item label="样本长度 (点数)" prop="sampleLength">
        <el-input v-model="formData.sampleLength" placeholder="请输入样本长度 (点数)" />
      </el-form-item>
      <el-form-item label="信号特定参数值" prop="signalParamValue">
        <el-input v-model="formData.signalParamValue" placeholder="请输入信号特定参数值" />
      </el-form-item>
      <el-form-item label="记录处理时间" prop="processedAt">
        <el-date-picker
          v-model="formData.processedAt"
          type="date"
          value-format="x"
          placeholder="选择记录处理时间"
        />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="submitForm" type="primary" :disabled="formLoading">确 定</el-button>
      <el-button @click="dialogVisible = false">取 消</el-button>
    </template>
  </Dialog>
</template>
<script setup lang="ts">
import { computed } from 'vue'
import { CsvRecordsApi, CsvRecordsVO } from '@/api/denoising/csvrecords'
import { getDictOptions, type DictDataType } from '@/utils/dict'

/** 包含带噪和纯净信号的CSV文件记录 表单 */
defineOptions({ name: 'CsvRecordsForm' })

const { t } = useI18n() // 国际化
const message = useMessage() // 消息弹窗

const dialogVisible = ref(false) // 弹窗的是否展示
const dialogTitle = ref('') // 弹窗的标题
const formLoading = ref(false) // 表单的加载中：1）修改时的数据加载；2）提交的按钮禁用
const formType = ref('') // 表单的类型：create - 新增；update - 修改
const formData = ref({
  id: undefined,
  fileName: undefined,
  csvFilePath: undefined,
  signalType: undefined,
  medium: undefined,
  signalSpecialType: undefined,
  sampleRate: undefined,
  sampleLength: undefined,
  signalParamValue: undefined,
  processedAt: undefined
})
const formRules = reactive({
  fileName: [{ required: true, message: '原始CSV文件名不能为空', trigger: 'blur' }],
  csvFilePath: [{ required: true, message: 'CSV文件的完整存储路径不能为空', trigger: 'blur' }],
  // signalType: [{ required: true, message: '信号类型不能为空', trigger: 'change' }],
  medium: [{ required: true, message: '传输介质不能为空', trigger: 'change' }]
})
const formRef = ref() // 表单 Ref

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
  if (formData.value.signalType) {
    const selectedSignalType = signalTypeDict.value.find(
      (dict) => dict.value === formData.value.signalType
    )?.label
    Object.entries(mediumPresets).forEach(([mediumName, config]) => {
      if (config.signalType === selectedSignalType) {
        availableMediums.push(mediumName)
      }
    })
  } else {
    availableMediums = mediumDict.value.map((d) => d.label)
  }

  if (formData.value.signalSpecialType) {
    const selectedSpecialType = signalSpecialTypeDict.value.find(
      (dict) => dict.value === formData.value.signalSpecialType
    )?.label
    availableMediums = availableMediums.filter((mediumName) => {
      const config = mediumPresets[mediumName]
      return config && config.signalSpecialType.includes(selectedSpecialType)
    })
  }

  return mediumDict.value.filter((dict) => availableMediums.includes(dict.label))
})

// 计算属性：根据选择过滤信号类型
const filteredSignalTypeDict = computed(() => {
  if (formData.value.medium) {
    const selectedMedium = mediumDict.value.find(
      (dict) => dict.value === formData.value.medium
    )?.label
    const config = mediumPresets[selectedMedium]
    if (config) {
      return signalTypeDict.value.filter((dict) => dict.label === config.signalType)
    }
  }
  return signalTypeDict.value
})

// 计算属性：根据选择过滤信号特有字段
const filteredSignalSpecialTypeDict = computed(() => {
  let availableSpecialTypes: string[] = []
  if (formData.value.medium) {
    const selectedMedium = mediumDict.value.find(
      (dict) => dict.value === formData.value.medium
    )?.label
    const config = mediumPresets[selectedMedium]
    if (config) {
      availableSpecialTypes = config.signalSpecialType
    }
  } else {
    // 如果没有选择传输介质，则显示所有可能的特有字段
    Object.values(mediumPresets).forEach((config) => {
      availableSpecialTypes.push(...config.signalSpecialType)
    })
    // 去重
    availableSpecialTypes = [...new Set(availableSpecialTypes)]
  }
  return signalSpecialTypeDict.value.filter((dict) => availableSpecialTypes.includes(dict.label))
})

/** 信号类型变化处理 */
const handleSignalTypeChange = (selectedValue: string) => {
  formData.value.medium = undefined
  formData.value.signalSpecialType = undefined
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
        formData.value.medium = String(mediumOption.value)
        // 自动选择后，可能需要进一步触发介质变化的逻辑
        handleMediumChange(formData.value.medium)
      }
    }
  }
}

/** 传输介质变化处理 */
const handleMediumChange = (selectedValue: string) => {
  formData.value.signalSpecialType = undefined
  if (selectedValue) {
    const selectedMedium = mediumDict.value.find((dict) => dict.value === selectedValue)?.label
    const config = mediumPresets[selectedMedium]
    if (config) {
      const signalTypeOption = signalTypeDict.value.find((dict) => dict.label === config.signalType)
      if (signalTypeOption) {
        formData.value.signalType = String(signalTypeOption.value)
      }
    }
  } else {
    formData.value.signalType = undefined
  }
}

/** 信号特有字段变化处理 */
const handleSignalSpecialTypeChange = (selectedValue: string) => {
  if (!selectedValue) return

  const selectedSpecialType = signalSpecialTypeDict.value.find(
    (dict) => dict.value === selectedValue
  )?.label

  // 查找包含此特有字段的传输介质
  const matchingMediumName = Object.keys(mediumPresets).find((mediumName) =>
    mediumPresets[mediumName].signalSpecialType.includes(selectedSpecialType)
  )

  if (matchingMediumName) {
    const mediumOption = mediumDict.value.find((dict) => dict.label === matchingMediumName)
    if (mediumOption) {
      formData.value.medium = String(mediumOption.value)
      handleMediumChange(formData.value.medium) // 触发介质和信号类型的联动更新
    }
  }
}

/** 打开弹窗 */
const open = async (type: string, id?: number) => {
  dialogVisible.value = true
  dialogTitle.value = t('action.' + type)
  formType.value = type
  resetForm()
  // 修改时，设置数据
  if (id) {
    formLoading.value = true
    try {
      formData.value = await CsvRecordsApi.getCsvRecord(id)
    } finally {
      formLoading.value = false
    }
  }
}
defineExpose({ open }) // 提供 open 方法，用于打开弹窗

/** 提交表单 */
const emit = defineEmits(['success']) // 定义 success 事件，用于操作成功后的回调
const submitForm = async () => {
  // 校验表单
  await formRef.value.validate()
  // 提交请求
  formLoading.value = true
  try {
    const data = formData.value as unknown as CsvRecordsVO
    if (formType.value === 'create') {
      await CsvRecordsApi.createCsvRecords(data)
      message.success(t('common.createSuccess'))
    } else {
      await CsvRecordsApi.updateCsvRecords(data)
      message.success(t('common.updateSuccess'))
    }
    dialogVisible.value = false
    // 发送操作成功的事件
    emit('success')
  } finally {
    formLoading.value = false
  }
}

/** 重置表单 */
const resetForm = () => {
  formData.value = {
    id: undefined,
    fileName: undefined,
    csvFilePath: undefined,
    signalType: undefined,
    medium: undefined,
    signalSpecialType: undefined,
    sampleRate: undefined,
    sampleLength: undefined,
    signalParamValue: undefined,
    processedAt: undefined
  }
  formRef.value?.resetFields()
}
</script>