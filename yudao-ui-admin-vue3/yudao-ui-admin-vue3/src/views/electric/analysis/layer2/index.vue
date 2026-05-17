<template>
  <ContentWrap>
    <div class="page-header">
      <h1 class="page-title">第二层智能分析</h1>
      <p class="page-description">
        先选择传输介质类型确定分析模型，然后选择对应的复信号进行深度分析
      </p>
    </div>

    <ContentWrap>
      <el-alert
        title="重要提示"
        type="warning"
        :closable="false"
        class="mb-20px"
      >
        <template #default>
          <div class="alert-content">
            <Icon icon="ep:warning-filled" class="mr-5px" />
            请先选择传输介质类型，系统将根据您的选择调用对应的AI分析模型：
            <ul class="model-list">
              <li><strong>串行通信线</strong> → 波特率分析模型</li>
              <li><strong>网线</strong> → 网络流量注入分析模型</li>
              <li><strong>视频线缆</strong> → 视频信号分析模型</li>
              <li><strong>被复线</strong> → 被复线分析模型</li>
            </ul>
          </div>
        </template>
      </el-alert>

      <div class="medium-selection-area">
        <el-card class="medium-card">
          <template #header>
            <div class="card-header">
              <Icon icon="ep:menu" class="mr-10px" />
              <span>选择传输介质类型</span>
            </div>
          </template>
          <div class="medium-grid">
            <div
              v-for="dict in mediumDict"
              :key="String(dict.value)"
              :class="['medium-item', { 'selected': queryParams.medium === dict.value }]"
              @click="selectMedium(String(dict.value))"
            >
              <div class="medium-icon">
                <Icon :icon="getMediumIcon(dict.label)" />
              </div>
              <div class="medium-label">{{ dict.label }}</div>
              <div class="medium-model">{{ getModelName(dict.label) }}</div>
            </div>
          </div>
        </el-card>
      </div>
    </ContentWrap>

    <ContentWrap v-if="queryParams.medium">
      <el-form
        class="-mb-15px"
        :model="queryParams"
        ref="queryFormRef"
        :inline="true"
        label-width="88px"
      >
        <el-form-item label="当前介质">
          <el-tag :type="getTagType(selectedMediumLabel)" size="large">
        <Icon :icon="getMediumIcon(selectedMediumLabel)" class="mr-5px" />
        {{ selectedMediumLabel }}
          </el-tag>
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
        <el-form-item label="信号注入" prop="signalInject">
          <el-select
        v-model="queryParams.signalInject"
        placeholder="请选择是否注入信号"
        class="!w-240px"
        clearable
          >
        <el-option label="无" value="无" />
        <el-option label="注入电磁背景信号" value="注入电磁背景信号" />
          </el-select>
        </el-form-item>
        <el-form-item label="信号特有字段" prop="signalSpecialType">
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
        <el-form-item label="IQ样本名" prop="fileName">
          <el-input
        v-model="queryParams.fileName"
        placeholder="请输入IQ样本名"
        clearable
        @keyup.enter="handleQuery"
        class="!w-240px"
          />
        </el-form-item>
        <el-form-item label="创建时间" prop="createTime">
          <el-date-picker
        v-model="queryParams.createTime"
        value-format="YYYY-MM-DD HH:mm:ss"
        type="daterange"
        start-placeholder="开始日期"
        end-placeholder="结束日期"
        :default-time="[new Date('1 00:00:00'), new Date('1 23:59:59')]"
        class="!w-280px"
          />
        </el-form-item>
        <el-form-item>
          <el-button @click="handleQuery"><Icon icon="ep:search" class="mr-5px" /> 搜索</el-button>
          <el-button @click="resetQuery"><Icon icon="ep:refresh" class="mr-5px" /> 重置</el-button>
          <el-button @click="clearMediumSelection" plain>
        <Icon icon="ep:close" class="mr-5px" /> 重新选择介质
          </el-button>
        </el-form-item>
      </el-form>
    </ContentWrap>

    <ContentWrap v-if="queryParams.medium">
      <div class="mb-10px flex items-center">
        <el-button
          type="primary"
          plain
          @click="performBatchLayer2Analysis"
          :disabled="selectedIds.length === 0"
          :loading="layer2Loading"
          size="large"
        >
          <Icon icon="ant-design:robot-filled" class="mr-5px" />
          开始 {{ selectedMediumLabel }} 分析 ({{ selectedIds.length }})
        </el-button>
        <el-button v-if="selectedIds.length > 0" @click="clearAllSelections" size="large" plain>
          清空所有选择
        </el-button>
        <span v-if="selectedIds.length === 0" class="ml-10px text-gray-400 text-xs">
          请勾选 {{ selectedMediumLabel }} 样本进行分析
        </span>
        <span v-else class="ml-10px text-green-600 text-xs">
          已跨页选择 {{ selectedIds.length }} 个 {{ selectedMediumLabel }} 样本
        </span>
      </div>

      <el-table
        ref="tableRef"
        v-loading="loading"
        :data="availableSamples"
        @select="handleRowSelect"
        @select-all="handleSelectAll"
        :row-key="row => row.id"
        style="width: 100%"
        border
        stripe
      >
        <el-table-column type="selection" width="55" align="center" reserve-selection />
        <el-table-column label="IQ样本ID" align="center" prop="id" width="100" />
        <el-table-column label="IQ样本名" align="center" prop="fileName" min-width="200" show-overflow-tooltip />
        <!-- <el-table-column label="信号特有字段" align="center" prop="signalSpecialType" width="130">
          <template #default="scope">
            <span>{{ scope.row.signalSpecialType || '-' }}</span>
          </template>
        </el-table-column> -->
        <el-table-column
          label="创建时间"
          align="center"
          prop="createTime"
          :formatter="dateFormatter"
          width="180px"
        />
      </el-table>

      <Pagination
        :total="total"
        v-model:page="queryParams.pageNo"
        v-model:limit="queryParams.pageSize"
        @pagination="loadIqSamples"
      />
    </ContentWrap>

    <el-dialog
      v-model="resultDialogVisible"
      :title="`${selectedMediumLabel}分析结果`"
      width="80%"
      :close-on-click-modal="false"
      destroy-on-close
    >
      <div class="dialog-content">
        <el-alert
          v-if="layer2Result?.message"
          :title="layer2Result.message"
          type="success"
          show-icon
          :closable="false"
          class="mb-20px"
        />

        <div v-if="layer2Loading" class="loading-area">
          <el-skeleton :loading="true" animated>
            <template #template>
              <el-skeleton-item variant="image" style="width: 100%; height: 500px;" />
            </template>
          </el-skeleton>
          <div class="loading-text">
            <Icon icon="eos-icons:loading" class="loading-icon" />
            正在使用 {{ getModelName(selectedMediumLabel) }} 模型分析中，请稍候...
          </div>
        </div>

        <div v-if="!layer2Loading && svgDataUrl" class="result-display">
          <div class="svg-container" ref="svgContainer">
            <img
              :src="svgDataUrl"
              alt="分析结果图表"
              class="result-svg"
              :style="{ transform: `scale(${zoomLevel})` }"
            />
          </div>
        </div>

        <div v-if="!layer2Loading && !svgDataUrl && layer2Result" class="no-result-display">
          <el-alert
            title="分析完成，但未生成图表"
            type="warning"
            show-icon
            :closable="false"
          >
            <template #default>
              <div>
                <p><strong>分析状态：</strong>{{ layer2Result.message }}</p>
                <p><strong>可能原因：</strong>Python服务在处理这些样本时未能成功生成SVG图表。</p>
                <p><strong>建议排查：</strong>请检查Python后端服务的日志，确认处理过程中是否有错误抛出。</p>
              </div>
            </template>
          </el-alert>
        </div>
      </div>

      <template #footer>
        <div class="dialog-footer">
          <el-button @click="resultDialogVisible = false" size="large">关闭</el-button>
        </div>
      </template>
    </el-dialog>
  </ContentWrap>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, reactive, nextTick } from 'vue'
import { dateFormatter } from '@/utils/formatTime'
import type { IqSampleVO, Layer2ResultVO, Layer2BatchRequest } from '@/api/electric/iqSample'
import { IqSampleApi } from '@/api/electric/iqSample'
import { getDictOptions, type DictDataType } from '@/utils/dict'
import { useMessage } from '@/hooks/web/useMessage'
import { useI18n } from '@/hooks/web/useI18n'
import type { ElTable } from 'element-plus'

defineOptions({ name: 'Layer2Analysis' })

const message = useMessage()
const { t } = useI18n()

// --- 响应式状态 ---
const loading = ref(true)
const layer2Loading = ref(false)
const layer2Result = ref<Layer2ResultVO | null>(null)
const availableSamples = ref<IqSampleVO[]>([])
const total = ref(0)
const queryFormRef = ref()
const tableRef = ref<InstanceType<typeof ElTable>>();
const resultDialogVisible = ref(false)
const zoomLevel = ref(1)

// --- 持久化选择状态 ---
const persistentSelectionMap = ref(new Map<number, IqSampleVO>());
const selectedIds = computed(() => Array.from(persistentSelectionMap.value.keys()));
const selectedSamples = computed(() => Array.from(persistentSelectionMap.value.values()));

const queryParams = reactive({
  pageNo: 1,
  pageSize: 10,
  id: undefined as string | undefined,
  fileName: undefined as string | undefined,
  medium: undefined as string | undefined,
  signalType: undefined as string | undefined,
  signalSpecialType: undefined as string | undefined,
  signalInject: undefined as string | undefined,
  createTime: [] as any[]
})

const mediumDict = ref<DictDataType[]>([])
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

// 新增：定义传输介质到信号特有字段的映射
const signalSpecialTypeOptions = {
  '串行通信线': ['9600', '14400', '19200', '38400', '56000'],
  '网线': ['20%', '40%', '60%', '80%', '100%'],
  '被复线': [ '图片','音频'],
  '视频线缆': ['59hz', '60hz']
}

// 计算当前选中介质对应的信号特有字段选项
const currentSignalSpecialTypeOptions = computed(() => {
  const selectedOption = mediumDict.value.find(dict => dict.value === queryParams.medium)
  const mediumLabel = selectedOption ? selectedOption.label : ''
  return signalSpecialTypeOptions[mediumLabel] || []
})

// --- 计算属性 ---
const selectedMediumLabel = computed(() => {
  if (!queryParams.medium) return ''
  const selected = mediumDict.value.find(dict => dict.value === queryParams.medium)
  return selected ? selected.label : ''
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
  const config = mediumPresets[selectedMedium.label as keyof typeof mediumPresets]
  if (!config) {
    return signalTypeDict.value
  }
  return signalTypeDict.value.filter(dict => dict.label === config.signalType)
})

const svgDataUrl = computed(() => {
  // ---【FIX】: 将属性名 svgContent 修改回 svg_content 以匹配API实际返回的字段 ---
  if (layer2Result.value?.svg_content) {
    return `data:image/svg+xml;base64,${layer2Result.value.svg_content}`;
  }
  if (layer2Result.value?.svgUrl) {
    return layer2Result.value.svgUrl;
  }
  return '';
});

// --- API方法映射 ---
const cableTypeConfig: Record<string, { apiMethod: keyof typeof IqSampleApi }> = {
  '串行通信线': { apiMethod: 'classifyBaudRateBatch' },
  '网线': { apiMethod: 'classifyNetworkProtocolBatch' },
  '视频线缆': { apiMethod: 'classifyVgaBatch' },
  '被复线': { apiMethod: 'classifyTwistedPairBatch' }
}

// --- UI辅助方法 ---
const getMediumIcon = (mediumLabel: string) => {
  const iconMap: Record<string, string> = {
    '串行通信线': 'ep:connection', '网线': 'ep:link', '视频线缆': 'ep:monitor', '被复线': 'ep:paperclip'
  }
  return iconMap[mediumLabel] || 'ep:cpu'
}

const getModelName = (mediumLabel: string) => {
  const modelMap: Record<string, string> = {
    '串行通信线': '波特率分析模型', '网线': '网络流量注入分析', '视频线缆': 'VGA信号分析模型', '被复线': '被复线分析模型'
  }
  return modelMap[mediumLabel] || '未知模型'
}

// --- 交互方法 ---
const selectMedium = (value: string) => {
  queryParams.medium = value
  handleMediumChange(value)
  persistentSelectionMap.value.clear();
  handleQuery()
}

const clearMediumSelection = () => {
  queryParams.medium = undefined
  queryParams.signalType = undefined
  queryParams.signalInject = undefined
  persistentSelectionMap.value.clear();
  availableSamples.value = []
  total.value = 0
}

const clearAllSelections = () => {
  persistentSelectionMap.value.clear();
  // 重新加载数据以更新表格的勾选状态
  loadIqSamples();
};

// 传输介质变化处理，联动信号类型
const handleMediumChange = (selectedValue: string) => {
  if (!selectedValue) {
    queryParams.signalType = undefined
    queryParams.signalSpecialType = undefined
    return
  }
  const selectedOption = mediumDict.value.find(dict => dict.value === selectedValue)
  const presetKey = selectedOption ? selectedOption.label : ''
  const config = mediumPresets[presetKey as keyof typeof mediumPresets]
  if (config) {
    const signalTypePreset = signalTypeDict.value.find(dict => dict.label === config.signalType)
    queryParams.signalType = signalTypePreset ? String(signalTypePreset.value) : undefined
  } else {
    queryParams.signalType = undefined
  }

  // 新增：根据选择的传输介质自动填充信号特有字段
  const specialTypeOptions = signalSpecialTypeOptions[presetKey as keyof typeof signalSpecialTypeOptions]
  if (specialTypeOptions && specialTypeOptions.length > 0) {
    queryParams.signalSpecialType = specialTypeOptions[0] // 默认选择第一个选项
  } else {
    queryParams.signalSpecialType = undefined // 如果没有对应的选项，则清空
  }
}

// 信号类型变化处理，联动传输介质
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
  const matchingMedium = Object.entries(mediumPresets).find(([_, config]) => {
    return config.signalType === selectedSignalType.label
  })
  if (matchingMedium) {
    const [mediumName] = matchingMedium
    const mediumOption = mediumDict.value.find(dict => dict.label === mediumName)
    if (mediumOption) {
      queryParams.medium = String(mediumOption.value)
    } else {
      const similarMedium = mediumDict.value.find(dict =>
        dict.label.includes('vga') ||
        dict.label.includes('VGA') ||
        dict.label.includes('视频') ||
        dict.label.includes('图传')
      )
      if (similarMedium) {
        queryParams.medium = String(similarMedium.value)
      }
    }
  } else {
    queryParams.medium = undefined
  }
}

// --- 核心数据流方法 ---
const loadIqSamples = async () => {
  if (!queryParams.medium) {
    availableSamples.value = []
    total.value = 0
    loading.value = false
    return
  }
  loading.value = true
  try {
    const data = await IqSampleApi.getIqSamplePage(queryParams)
    availableSamples.value = data.list || []
    total.value = data.total || 0

    // Restore selection state for the current page
    await nextTick();
    if (tableRef.value) {
      availableSamples.value.forEach(row => {
        if (persistentSelectionMap.value.has(row.id)) {
          tableRef.value!.toggleRowSelection(row, true);
        } else {
          // 确保在数据刷新后，不在选择列表中的行是未勾选状态
          tableRef.value!.toggleRowSelection(row, false);
        }
      });
    }

  } catch (e: any) {
    message.error(`加载IQ样本失败: ${e.message}`)
  } finally {
    loading.value = false
  }
}

const handleQuery = () => {
  queryParams.pageNo = 1
  loadIqSamples()
}

const resetQuery = () => {
  queryFormRef.value?.resetFields()
  handleQuery()
}

const handleRowSelect = (selection: IqSampleVO[], row: IqSampleVO) => {
  const isSelected = selection.some(item => item.id === row.id);
  if (isSelected) {
    persistentSelectionMap.value.set(row.id, row);
  } else {
    persistentSelectionMap.value.delete(row.id);
  }
};

const handleSelectAll = (selection: IqSampleVO[]) => {
  const isSelectAll = selection.length > 0;
  availableSamples.value.forEach(row => {
    if (isSelectAll) {
      persistentSelectionMap.value.set(row.id, row);
    } else {
      persistentSelectionMap.value.delete(row.id);
    }
  });
};


const performBatchLayer2Analysis = async () => {
  if (selectedIds.value.length === 0) {
    message.warning('请至少选择一个样本进行分析')
    return
  }
  const mediumLabel = selectedMediumLabel.value

  // 特殊验证：当选择“网线”时
  if (mediumLabel === '网线') {
    const requiredCategories = ['20', '40', '60', '80', '100']
    const selectedSpecialTypes = selectedSamples.value.map((sample) => sample.signalSpecialType)

    const foundCategories = new Set<string>()

    for (const type of selectedSpecialTypes) {
      if (type) {
        for (const category of requiredCategories) {
          if (type.includes(category) && !foundCategories.has(category)) {
            foundCategories.add(category)
          }
        }
      }
    }

    if (foundCategories.size < requiredCategories.length) {
      const missingCategories = requiredCategories.filter((c) => !foundCategories.has(c))
      message.warning(
        `进行网线分析时，必须在“信号特有字段”中包含 "20", "40", "60", "80", "100" 的样本各至少一个。请补充选择缺少以下类别的样本：${missingCategories.join(
          ', '
        )}`
      )
      return
    }
  }

  // 【新增】特殊验证：当选择“视频线缆”时
  if (mediumLabel === '视频线缆') {
    const selectedSpecialTypes = selectedSamples.value.map(sample => sample.signalSpecialType);
    const has59hz = selectedSpecialTypes.includes('59hz');
    const has60hz = selectedSpecialTypes.includes('60hz');

    if (!has59hz || !has60hz) {
      const missing = [];
      if (!has59hz) missing.push('59hz');
      if (!has60hz) missing.push('60hz');
      message.warning(
        `进行视频线缆分析时，必须同时选择“信号特有字段”为 "59hz" 和 "60hz" 的样本。请补充选择缺少以下类别的样本：${missing.join(' 和 ')}`
      );
      return;
    }
  }

  const config = cableTypeConfig[mediumLabel]
  if (!config) {
    message.error(`未找到 ${mediumLabel} 对应的分析配置`)
    return
  }

  // ---【核心修改】: 创建包含 ids 和每个样本对应的 signalSpecialTypes 的请求体 ---
  const specialTypes = selectedSamples.value.map(sample => sample.signalSpecialType || '');
  const requestPayload: Layer2BatchRequest = {
    ids: selectedIds.value,
    signalSpecialTypes: specialTypes
  };

  try {
    await message.confirm(`确定要对选中的 ${selectedIds.value.length} 个${mediumLabel}样本进行分析吗？`);
    layer2Loading.value = true;
    resultDialogVisible.value = true;
    layer2Result.value = null; // 重置之前的结果

    // --- 调用 API 时传递新的请求体 ---
    const apiMethod = IqSampleApi[config.apiMethod] as (payload: Layer2BatchRequest) => Promise<Layer2ResultVO>;
    const result = await apiMethod(requestPayload); // 传递包含 ids 和特殊字段集合的对象

    layer2Result.value = result;
    if (result.svg_content || result.svgUrl) {
        message.success('分析完成！');
    } else {
        message.info(result.message || '分析完成，但未返回图表。');
    }

  } catch (error: any) {
    if (error === 'cancel') {
        // 用户取消操作，无需提示
        return;
    }
    // 显示错误信息，如果 error.message 存在则用它，否则用通用消息
    const errorMessage = error?.message || '分析过程中发生未知错误';
    message.error(errorMessage);
    layer2Result.value = { message: `分析失败: ${errorMessage}` }; // 在弹窗中显示错误

  } finally {
    layer2Loading.value = false;
  }
}

const getTagType = (medium: string) => {
  const tagMap: Record<string, string> = {
    '串行通信线': 'success', '网线': 'primary', '视频线缆': 'warning', '被复线': 'danger'
  }
  return tagMap[medium] || 'info'
}

onMounted(() => {
  mediumDict.value = getDictOptions('medium_type')
})
</script>

<style scoped>
/* 样式与你提供的版本保持一致 */
.page-header { text-align: center; margin-bottom: 24px; padding: 24px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; border-radius: 8px; box-shadow: 0 4px 15px rgba(0, 0, 0, 0.2); }
.page-title { font-size: 28px; font-weight: 700; margin: 0 0 8px 0; }
.page-description { font-size: 16px; margin: 0; opacity: 0.9; }
.alert-content { font-size: 14px; line-height: 1.6; }
.model-list { margin: 10px 0 0 0; padding-left: 20px; }
.model-list li { margin: 5px 0; }
.medium-selection-area { margin-bottom: 20px; }
.medium-card .card-header { display: flex; align-items: center; font-weight: 600; font-size: 16px; }
.medium-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 16px; padding: 20px 0; }
.medium-item { border: 2px solid #e4e7ed; border-radius: 8px; padding: 20px; text-align: center; cursor: pointer; transition: all 0.3s ease; background: white; }
.medium-item:hover { border-color: #409eff; background: #f0f9ff; transform: translateY(-2px); box-shadow: 0 4px 12px rgba(64, 158, 255, 0.15); }
.medium-item.selected { border-color: #409eff; background: #ecf5ff; box-shadow: 0 0 0 1px #409eff; }
.medium-icon { font-size: 36px; color: #409eff; margin-bottom: 12px; }
.medium-label { font-size: 16px; font-weight: 600; color: #303133; margin-bottom: 8px; }
.medium-model { font-size: 12px; color: #909399; background: #f5f7fa; padding: 4px 8px; border-radius: 4px; display: inline-block; }
.dialog-content { min-height: 400px; }
.loading-area { position: relative; min-height: 500px; }
.loading-text { position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%); display: flex; align-items: center; font-size: 16px; color: #409eff; font-weight: 500; }
.loading-icon { font-size: 20px; margin-right: 8px; animation: rotate 2s linear infinite; }
@keyframes rotate { 0% { transform: rotate(0deg); } 100% { transform: rotate(360deg); } }
.result-display { background: #f8f9fa; border-radius: 8px; overflow: hidden; }
.svg-container { padding: 20px; text-align: center; background: white; min-height: 400px; max-height: 70vh; overflow: auto; }
.result-svg { max-width: 100%; height: auto; border-radius: 4px; transition: transform 0.3s ease; background: white; box-shadow: 0 2px 8px rgba(0,0,0,0.1); transform-origin: center center; }
.no-result-display { padding: 40px; text-align: center; background: #fff9eb; border-radius: 8px; margin: 20px 0; }
.dialog-footer { display: flex; justify-content: flex-end; gap: 12px; }
.flex.items-center { display: flex; align-items: center; gap: 10px; }
</style>