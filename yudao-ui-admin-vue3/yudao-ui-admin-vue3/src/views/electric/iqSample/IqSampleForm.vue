<template>
  <Dialog :title="dialogTitle" v-model="dialogVisible">
    <el-form
      ref="formRef"
      :model="formData"
      :rules="formRules"
      label-width="100px"
      v-loading="formLoading"
    >
      <el-form-item label="文件存储路径" prop="path">
        <el-input v-model="formData.path" placeholder="请输入文件存储路径" />
      </el-form-item>
      <el-form-item label="文件名" prop="fileName">
        <el-input v-model="formData.fileName" placeholder="请输入文件名" />
      </el-form-item>
      
      <!-- 【修改】为传输介质选择框添加 @change 事件 -->
      <el-form-item label="传输介质" prop="medium">
        <el-select 
          v-model="formData.medium" 
          placeholder="请选择传输介质以加载预设"
          @change="handleMediumChange"
          clearable
        >
           <el-option
            v-for="dict in mediumTypeDict"
            :key="dict.value"
            :label="dict.label"
            :value="dict.value"
          />
        </el-select>
      </el-form-item>
<!-- 
      <el-form-item label="信号类型" prop="signalType">
        <el-select v-model="formData.signalType" placeholder="请选择信号类型" :disabled="!formData.medium">
          <el-option
            v-for="dict in filteredSignalTypeDict"
            :key="dict.value"
            :label="dict.label"
            :value="dict.value"
          />
        </el-select>
      </el-form-item> -->
      
      <el-form-item label="捕获样本数" prop="samplesPerCapture">
        <el-input v-model="formData.samplesPerCapture" placeholder="请输入捕获样本数" />
      </el-form-item>
      <el-form-item label="中心频率(Hz)" prop="centerFrequency">
        <el-input-number v-model="formData.centerFrequency" placeholder="请输入中心频率(Hz)" class="w-full" :controls="false" />
      </el-form-item>
      <el-form-item label="带宽(Hz)" prop="bandwidth">
        <el-input-number v-model="formData.bandwidth" placeholder="请输入带宽(Hz)" class="w-full" :controls="false" />
      </el-form-item>
      <el-form-item label="信号是否注入" prop="signalInject">
        <el-input v-model="formData.signalInject" placeholder="请输入是否注入" />
      </el-form-item>
      <el-form-item label="参考电平" prop="referenceLevel">
        <el-input-number v-model="formData.referenceLevel" placeholder="请输入参考电平" class="w-full" :controls="false" />
      </el-form-item>
      <el-form-item label="比例因子" prop="scaleFactor">
        <el-input v-model="formData.scaleFactor" placeholder="请输入比例因子" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="submitForm" type="primary" :disabled="formLoading">确 定</el-button>
      <el-button @click="dialogVisible = false">取 消</el-button>
    </template>
  </Dialog>
</template>
<script setup lang="ts">
import { ref, reactive } from 'vue'
import { IqSampleApi, IqSampleVO } from '@/api/electric/iqSample'
import { getDictOptions } from '@/utils/dict'
import { useI18n } from '@/hooks/web/useI18n'
import { useMessage } from '@/hooks/web/useMessage'

/** IQ样本 表单 */
defineOptions({ name: 'IqSampleForm' })

const { t } = useI18n() 
const message = useMessage() 

const dialogVisible = ref(false)
const dialogTitle = ref('')
const formLoading = ref(false)
const formType = ref('')
const formData = ref({
  id: undefined,
  path: undefined,
  fileName: undefined,
  signalType: undefined,
  samplesPerCapture: undefined,
  medium: undefined,
  centerFrequency: undefined,
  bandwidth: undefined,
  signalStructure: undefined,
  referenceLevel: undefined,
  scaleFactor: undefined,
})
const formRules = reactive({
  medium: [{ required: true, message: '传输介质不能为空', trigger: 'change' }]
})
const formRef = ref()

// 字典数据
const signalTypeDict = ref(getDictOptions('electric_type')) 
const mediumTypeDict = ref(getDictOptions('medium_type'))

// 过滤后的信号类型选项
const filteredSignalTypeDict = ref(getDictOptions('electric_type')) 

// 【核心修改】更新参数预设对象，加入新的信号类型逻辑
const mediumPresets = {
  '串行通信线': {
    centerFrequency: 350000,
    bandwidth: 500000,
    samplesPerCapture: 31250000,
    referenceLevel: -20,
    signalType: '指令控制报文' // 规则 1
  },
  '网线': {
    centerFrequency: 10000000,
    bandwidth: 5000000,
    samplesPerCapture: 307200000,
    referenceLevel: -10,
    signalType: '数据报文信号' // 规则 2
  },
  '被复线': {
    centerFrequency: 20000000,
    bandwidth: 40000000,
    samplesPerCapture: 50000000,
    referenceLevel: -10,
    signalType: '数据报文信号' // 规则 2
  },
  '视频线缆': {
    centerFrequency: undefined, // 可根据需要设置VGA的默认参数
    bandwidth: undefined,
    samplesPerCapture: undefined,
    referenceLevel: undefined,
    signalType: '视频图传信号' // 规则 3
  }
}

// 根据传输介质获取对应的信号类型选项
const getSignalTypesByMedium = (mediumLabel: string) => {
  if (!mediumLabel) {
    // 如果没有选择传输介质，返回所有信号类型
    return signalTypeDict.value
  }
  
  const config = mediumPresets[mediumLabel]
  if (config && config.signalType) {
    // 如果找到预设，只返回对应的信号类型
    return signalTypeDict.value.filter(dict => dict.label === config.signalType)
  }
  
  // 如果没有找到预设，返回所有信号类型
  return signalTypeDict.value
}

// 【核心修改】处理传输介质变化的函数
const handleMediumChange = (selectedValue: string) => {
  console.log('传输介质变化:', selectedValue);
  
  // 查找当前选择值对应的预设配置的标签(label)
  const selectedOption = mediumTypeDict.value.find(dict => dict.value === selectedValue);
  const presetKey = selectedOption ? selectedOption.label : ''; 
  console.log('预设键值:', presetKey);
  
  // 更新信号类型下拉框选项
  filteredSignalTypeDict.value = getSignalTypesByMedium(presetKey);
  console.log('过滤后的信号类型选项:', filteredSignalTypeDict.value);
  
  const config = mediumPresets[presetKey];
  console.log('找到的配置:', config);

  if (config) {
    // 如果找到了预设值，则填充表单
    formData.value.centerFrequency = config.centerFrequency;
    formData.value.bandwidth = config.bandwidth;
    formData.value.samplesPerCapture = config.samplesPerCapture;
    formData.value.referenceLevel = config.referenceLevel;
    
    // 自动填充信号类型，需要根据标签找到实际的字典值
    const signalTypePreset = signalTypeDict.value.find(dict => dict.label === config.signalType);
    console.log('找到的信号类型预设:', signalTypePreset);
    
    if (signalTypePreset) {
      formData.value.signalType = signalTypePreset.value;
      console.log('设置信号类型为:', signalTypePreset.value);
    } else {
      formData.value.signalType = undefined; // 如果字典中没有匹配项则清空
      console.log('没有找到匹配的信号类型，清空');
    }
    
  } else {
    // 如果清空选项或选项没有预设，则清空所有关联字段
    formData.value.centerFrequency = undefined;
    formData.value.bandwidth = undefined;
    formData.value.samplesPerCapture = undefined;
    formData.value.referenceLevel = undefined;
    formData.value.signalType = undefined;
    // 重置信号类型选项为全部选项
    filteredSignalTypeDict.value = signalTypeDict.value;
    console.log('清空所有字段');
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
      formData.value = await IqSampleApi.getIqSample(id)
    } finally {
      formLoading.value = false
    }
  }
}
defineExpose({ open })

/** 提交表单 */
const emit = defineEmits(['success'])
const submitForm = async () => {
  await formRef.value.validate()
  formLoading.value = true
  try {
    const data = formData.value as unknown as IqSampleVO
    if (formType.value === 'create') {
      await IqSampleApi.createIqSample(data)
      message.success(t('common.createSuccess'))
    } else {
      await IqSampleApi.updateIqSample(data)
      message.success(t('common.updateSuccess'))
    }
    dialogVisible.value = false
    emit('success')
  } finally {
    formLoading.value = false
  }
}

/** 重置表单 */
const resetForm = () => {
  formData.value = {
    id: undefined,
    path: undefined,
    fileName: undefined,
    signalType: undefined,
    samplesPerCapture: undefined,
    medium: undefined,
    centerFrequency: undefined,
    bandwidth: undefined,
    signalStructure: undefined,
    referenceLevel: undefined,
    scaleFactor: undefined,
  }
  // 重置信号类型选项为全部选项
  filteredSignalTypeDict.value = signalTypeDict.value
  formRef.value?.resetFields()
}
</script>

<style scoped>
.w-full {
  width: 100%;
}
</style>
