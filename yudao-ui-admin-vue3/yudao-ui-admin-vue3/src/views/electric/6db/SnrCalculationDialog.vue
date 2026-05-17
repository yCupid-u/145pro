<script setup lang="ts">
import { ref, reactive, defineEmits, defineExpose, computed, nextTick } from 'vue';
import { ElMessage, type FormInstance, type ElTable } from 'element-plus';
import { Search, Refresh, InfoFilled } from '@element-plus/icons-vue';
import { getIqSamplePage, getIqDataForVisualization } from '@/api/electric/6db';
import type { IqSampleRespVO, IqSamplePageReqVO } from '@/api/electric/6db';
import { getDictOptions, type DictData } from '@/utils/dict';
import { formatDate } from '@/utils/formatTime';
import { watch } from 'vue';

// --- Component Definition ---
const emit = defineEmits(['selected']);

// --- Props-like State (set via open method) ---
const uninjectedSampleInfo = ref<{ id: number; peakAmplitude: number; fileName: string; plotData: [number, number][]; medium: string } | null>(null);

// --- Reactive State ---
const dialogVisible = ref(false);
const loading = ref(true);
const isCalculating = ref(false); 
const total = ref(0);
const sampleList = ref<IqSampleRespVO[]>([]);
const queryFormRef = ref<FormInstance>();
const tableRef = ref<InstanceType<typeof ElTable>>();

// --- Persistent Selection State ---
const persistentSelectionMap = ref(new Map<number, IqSampleRespVO>());
const selectedSamples = computed(() => Array.from(persistentSelectionMap.value.values()));

const queryParams = reactive<IqSamplePageReqVO>({
  pageNo: 1,
  pageSize: 10,
  fileName: '',
  medium: undefined,
  signalType: undefined,
  signalSpecialType: undefined,
  signalInject: undefined,
  createTime: undefined,
});

const targetFrequencyMhz = ref<number | null>(null);
const snrResults = reactive<Record<number, number | string>>({});
const injectedAmplitudes = reactive<Record<number, number | string>>({});
const averageSnr = ref<number | null>(null);
const averageSnrFrameCount = ref<number>(0);

// 存储两个信号计算的幅值
const calculatedNoiseFloor = ref<number | null>(null); // 背景信号局部峰值
const calculatedInjectedAmps = ref<Record<number, number | null>>({}); // 各注入信号局部峰值

// --- Dictionaries and Presets ---
const mediumDict = ref<DictData[]>(getDictOptions('medium_type'));
const signalTypeDict = ref<DictData[]>(getDictOptions('electric_type'));

const mediumPresets = {
  'com': { signalType: '指令控制报文' },
  'net': { signalType: '数据报文信号' },
  'bfx': { signalType: '数据报文信号' },
  'vga': { signalType: '视频图传信号' }
};

const mediumFrequencyMap = {
  'com': 0.387,
  'net': 63.844,
  'bfx': 204.8,
  'vga': 208.4,
  '串行通信线': 0.387,
  '网线': 63.844,
  '被复线': 207.8,
  '视频线缆': 208.4
};

// --- Computed Properties for Search Filters ---
const filteredMediumDict = computed(() => {
  if (!queryParams.signalType) return mediumDict.value;
  const selectedSignalType = signalTypeDict.value.find(dict => dict.value === queryParams.signalType);
  if (!selectedSignalType) return mediumDict.value;
  const availableMediumValues: string[] = [];
  Object.entries(mediumPresets).forEach(([mediumValue, config]) => {
    if (config.signalType === selectedSignalType.label) {
      availableMediumValues.push(mediumValue);
    }
  });
  return mediumDict.value.filter(dict => availableMediumValues.includes(dict.value as string));
});

const filteredSignalTypeDict = computed(() => {
  if (!queryParams.medium) return signalTypeDict.value;
  const config = mediumPresets[queryParams.medium];
  if (!config) return signalTypeDict.value;
  return signalTypeDict.value.filter(dict => dict.label === config.signalType);
});

// --- Core Logic ---
const hasSetFrequency = ref(false);

watch(() => uninjectedSampleInfo.value, (newInfo) => {
  if (newInfo && !hasSetFrequency.value) {
    const mediumValue = newInfo.medium;
    if (mediumValue && mediumFrequencyMap[mediumValue] !== undefined) {
      targetFrequencyMhz.value = mediumFrequencyMap[mediumValue];
      hasSetFrequency.value = true;
      return;
    }
    const mediumEntry = mediumDict.value.find(d => d.label === mediumValue);
    if (mediumEntry && mediumFrequencyMap[mediumEntry.value] !== undefined) {
      targetFrequencyMhz.value = mediumFrequencyMap[mediumEntry.value];
      hasSetFrequency.value = true;
      return;
    }
    ElMessage.warning(`未找到预设频点，接收到的介质值为: "${mediumValue}"`);
  }
}, { deep: true });

/**
 * Opens the dialog, receives uninjected signal info, and fetches the initial list.
 * @param uninjectedInfo - Info about the base signal, now including plotData and medium.
 */
const open = (uninjectedInfo: { id: number; peakAmplitude: number; fileName: string; plotData: [number, number][]; medium: string }) => {
  Object.keys(snrResults).forEach(key => delete snrResults[key]);
  Object.keys(injectedAmplitudes).forEach(key => delete injectedAmplitudes[key]);
  queryParams.pageNo = 1;
  averageSnr.value = null;
  averageSnrFrameCount.value = 0;
  persistentSelectionMap.value.clear();
  
  if (!uninjectedSampleInfo.value || uninjectedSampleInfo.value.id !== uninjectedInfo.id) {
    targetFrequencyMhz.value = null;
    hasSetFrequency.value = false;
  }
  
  calculatedNoiseFloor.value = null;
  Object.keys(calculatedInjectedAmps.value).forEach(key => delete calculatedInjectedAmps.value[key]);

  uninjectedSampleInfo.value = uninjectedInfo;
  dialogVisible.value = true;
  getList();
};

/**
 * Fetches the paginated list of all IQ samples.
 */
async function getList() {
  loading.value = true;
  try {
    const data = await getIqSamplePage(queryParams);
    sampleList.value = data.list;
    total.value = data.total;
    
    await nextTick();
    if (tableRef.value) {
      sampleList.value.forEach(row => {
        if (persistentSelectionMap.value.has(row.id)) {
          tableRef.value!.toggleRowSelection(row, true);
        }
      });
    }
  } catch (error) {
    ElMessage.error('加载样本列表失败');
    console.error('API Error in getIqSamplePage:', error);
  } finally {
    loading.value = false;
  }
}

/**
 * Handles the search button click. Resets to the first page and fetches the list.
 */
function handleQuery() {
  queryParams.pageNo = 1;
  getList();
}

/**
 * Resets the query form to its default state and fetches the list.
 */
function resetQuery() {
  queryFormRef.value?.resetFields();
  handleQuery();
}

/**
 * Handles single row selection checkbox toggle.
 */
const handleRowSelect = (selection: IqSampleRespVO[], row: IqSampleRespVO) => {
  const isSelected = selection.some(item => item.id === row.id);
  if (isSelected) {
    persistentSelectionMap.value.set(row.id, row);
  } else {
    persistentSelectionMap.value.delete(row.id);
  }
};

/**
 * Handles the 'select all' checkbox on the current page.
 */
const handleSelectAll = (selection: IqSampleRespVO[]) => {
  const isSelectAll = selection.length > 0;
  sampleList.value.forEach(row => {
    if (isSelectAll) {
      persistentSelectionMap.value.set(row.id, row);
    } else {
      persistentSelectionMap.value.delete(row.id);
    }
  });
};


/**
 * Finds the peak amplitude within a specified frequency window around a target frequency.
 * @param data The FFT plot data, an array of [frequency, amplitude] tuples.
 * @param targetFreq The target frequency in Hz.
 * @param windowHz The search window size in Hz.
 * @returns The peak amplitude found in the window, or -Infinity if no points are in the window.
 */
function findPeakAmplitudeNearFrequency(data: [number, number][], targetFreq: number, windowHz: number): number {
  if (!data || data.length === 0) {
    return -Infinity;
  }

  const halfWindow = windowHz / 2;
  const lowerBound = targetFreq - halfWindow;
  const upperBound = targetFreq + halfWindow;

  let maxAmplitude = -Infinity;
  let foundPeak = false;

  for (const [currentFreq, currentAmp] of data) {
    if (currentFreq >= lowerBound && currentFreq <= upperBound) {
      if (currentAmp > maxAmplitude) {
        maxAmplitude = currentAmp;
      }
      foundPeak = true;
    }
  }
  
  return foundPeak ? maxAmplitude : -Infinity;
}

/**
 * Clears all selections and calculation results.
 */
function clearAllSelections() {
  persistentSelectionMap.value.clear();
  tableRef.value?.clearSelection();
  Object.keys(snrResults).forEach(key => delete snrResults[key]);
  Object.keys(injectedAmplitudes).forEach(key => delete injectedAmplitudes[key]);
  Object.keys(calculatedInjectedAmps.value).forEach(key => delete calculatedInjectedAmps.value[key]);
  averageSnr.value = null;
  averageSnrFrameCount.value = 0;
  calculatedNoiseFloor.value = null;
  ElMessage.info('已清空所有选择和计算结果');
}


/**
 * Calculates SNR, power, and average SNR for all selected samples.
 */
async function handleCalculateForSelection() {
  if (targetFrequencyMhz.value === null && uninjectedSampleInfo.value?.medium) {
    const mediumValue = uninjectedSampleInfo.value.medium;
    if (mediumValue && mediumFrequencyMap[mediumValue] !== undefined) {
      targetFrequencyMhz.value = mediumFrequencyMap[mediumValue];
      hasSetFrequency.value = true;
      ElMessage.info(`已自动设置频点为 ${targetFrequencyMhz.value} MHz (根据 ${mediumValue})`);
    } 
    else {
      const mediumEntry = mediumDict.value.find(d => d.label === mediumValue);
      if (mediumEntry && mediumFrequencyMap[mediumEntry.value] !== undefined) {
        targetFrequencyMhz.value = mediumFrequencyMap[mediumEntry.value];
        hasSetFrequency.value = true;
        ElMessage.info(`已自动设置频点为 ${targetFrequencyMhz.value} MHz (根据 ${mediumValue})`);
      }
    }
  }
  
  if (targetFrequencyMhz.value === null) {
    ElMessage.warning('请输入要计算的频点 (MHz)！传输介质信息未能正确匹配预设频点。');
    return;
  }
  
  // 【关键修复】: 增强对背景信号及其频谱数据的检查
  if (!uninjectedSampleInfo.value || !uninjectedSampleInfo.value.plotData || uninjectedSampleInfo.value.plotData.length === 0) {
    ElMessage.error('背景信号基准或其频谱数据(plotData)丢失/为空，无法计算。');
    return;
  }

  if (selectedSamples.value.length === 0) {
    ElMessage.warning('请至少选择一个样本进行计算！');
    return;
  }

  isCalculating.value = true;
  averageSnr.value = null;
  averageSnrFrameCount.value = 0;
  
  const currentFreq = targetFrequencyMhz.value; 
  const freqInHz = currentFreq * 1_000_000;
  const SEARCH_WINDOW_HZ = 50_000;

  // 【逻辑修正】: 计算背景信号在目标频点的局部峰值作为噪声基准
  const noiseFloorDb = findPeakAmplitudeNearFrequency(uninjectedSampleInfo.value.plotData, freqInHz, SEARCH_WINDOW_HZ);

  if (noiseFloorDb === -Infinity) {
    ElMessage.error(`在背景信号的目标频点 ${currentFreq} MHz 附近未找到有效的噪声基准。`);
    isCalculating.value = false;
    return;
  }
  
  calculatedNoiseFloor.value = noiseFloorDb;

  for (const sample of selectedSamples.value) {
    snrResults[sample.id] = '计算中...';
    injectedAmplitudes[sample.id] = '计算中...';
  }

  try {
    for (const sample of selectedSamples.value) {
      try {
        const iqData = await getIqDataForVisualization(sample.id);
        if (!iqData?.fftMagnitudeDb?.length) throw new Error('无FFT数据');
        
        const freqStep = sample.bandwidth / iqData.fftMagnitudeDb.length;
        const startFreq = sample.centerFrequency - sample.bandwidth / 2;
        const plotData: [number, number][] = iqData.fftMagnitudeDb.map((amp, i) => [startFreq + i * freqStep, amp]);

        const injectedAmplitude = findPeakAmplitudeNearFrequency(plotData, freqInHz, SEARCH_WINDOW_HZ);
        
        calculatedInjectedAmps.value[sample.id] = injectedAmplitude === -Infinity ? null : injectedAmplitude;
        
        if (injectedAmplitude === -Infinity) {
            snrResults[sample.id] = 'N/A';
            injectedAmplitudes[sample.id] = 'N/A';
        } else {
          // 【逻辑修正】: 使用标准公式 SNR = 信号 - 噪声
          const snr = injectedAmplitude - noiseFloorDb;
          snrResults[sample.id] = snr;
          injectedAmplitudes[sample.id] = injectedAmplitude;
        }
      } catch (error) {
        snrResults[sample.id] = '计算失败';
        injectedAmplitudes[sample.id] = '计算失败';
      }
    }

    const validSnrValues = selectedSamples.value
      .map(sample => snrResults[sample.id])
      .filter((value): value is number => typeof value === 'number');

    averageSnrFrameCount.value = validSnrValues.length;

    if (validSnrValues.length > 0) {
      const sum = validSnrValues.reduce((acc, val) => acc + val, 0);
      averageSnr.value = sum / validSnrValues.length;
      ElMessage.success(`共计算 ${averageSnrFrameCount.value} 帧, 平均SNR为: ${averageSnr.value.toFixed(2)} dB`);
    } else {
      ElMessage.info('没有可用于计算平均值的有效SNR结果。');
    }
  } finally {
    isCalculating.value = false;
    hasSetFrequency.value = true;
  }
}

// --- Expose Methods ---
defineExpose({ open });
</script>

<template>
  <el-dialog v-model="dialogVisible" title="信噪比（SNR）计算" width="80%" append-to-body>
    <div class="snr-dialog-content">
      <!-- Search Form -->
      <el-form ref="queryFormRef" :model="queryParams" :inline="true" label-width="88px">
        <el-form-item label="文件名" prop="fileName">
          <el-input
            v-model="queryParams.fileName"
            placeholder="请输入文件名"
            clearable
            @keyup.enter="handleQuery"
            class="!w-240px"
          />
        </el-form-item>
        
        <el-form-item label="特殊字段" prop="signalSpecialType">
          <el-input
            v-model="queryParams.signalSpecialType"
            placeholder="请输入信号特殊字段"
            clearable
            @keyup.enter="handleQuery"
            class="!w-240px"
          />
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

        <el-form-item label="传输介质" prop="medium">
          <el-select
            v-model="queryParams.medium"
            placeholder="请选择传输介质"
            clearable
            class="!w-240px"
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
          >
            <el-option
              v-for="dict in filteredSignalTypeDict"
              :key="dict.value"
              :label="dict.label"
              :value="dict.value"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="采集时间" prop="createTime">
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
          <el-button @click="handleQuery" :disabled="isCalculating"><el-icon class="mr-5px"><Search /></el-icon> 搜索</el-button>
          <el-button @click="resetQuery" :disabled="isCalculating"><el-icon class="mr-5px"><Refresh /></el-icon> 重置</el-button>
        </el-form-item>
      </el-form>

      <el-divider />

      <!-- Input and Action Area -->
      <el-form :inline="true" @submit.prevent>
        <el-form-item label="背景信号文件名">
          <el-input :model-value="uninjectedSampleInfo?.fileName" disabled class="!w-200px" />
        </el-form-item>
        <el-form-item label="信号峰值功率(mW)">
          <el-input :model-value="uninjectedSampleInfo ? Math.pow(10, uninjectedSampleInfo.peakAmplitude / 10).toExponential(2) : ''" disabled class="!w-200px" />
        </el-form-item>
        <!-- <el-form-item label="当前计算频点(MHz)">
          <el-input :model-value="targetFrequencyMhz !== null ? targetFrequencyMhz.toFixed(3) : '未设置'" disabled class="!w-200px">
            <template #append>
              <el-tooltip content="根据传输介质自动设置的频点" placement="top">
                <el-icon><InfoFilled /></el-icon>
              </el-tooltip>
            </template>
          </el-input>
        </el-form-item> -->
        <!-- <el-form-item label="指定计算频点(MHz)">
          <el-input-number
            v-model="targetFrequencyMhz"
            placeholder="请输入频率 (MHz)"
            :controls="false"
            :disabled="isCalculating"
            class="!w-200px"
            @keyup.enter="handleCalculateForSelection"
          />
        </el-form-item> -->
        <el-form-item>
          <el-button type="primary" @click="handleCalculateForSelection" :disabled="selectedSamples.length === 0 || isCalculating" :loading="isCalculating">
            计算选中项 ({{ selectedSamples.length }})
          </el-button>
           <el-button v-if="selectedSamples.length > 0" @click="clearAllSelections" :disabled="isCalculating">
            清空所有选项
          </el-button>
        </el-form-item>
        <el-form-item v-if="averageSnr !== null" label="平均信噪比">
           <el-input 
            :model-value="`共计算 ${averageSnrFrameCount} 帧信号，平均信噪比SNR为 ${averageSnr.toFixed(2)} dB`" 
            disabled 
            class="!w-350px" 
          />
        </el-form-item>
        <!-- <el-form-item v-if="calculatedNoiseFloor !== null" label="计算用幅值">
          <el-input 
            :model-value="`背景信号全局峰值: ${calculatedNoiseFloor.toFixed(2)} dBm`" 
            disabled 
            class="!w-350px" 
          />
        </el-form-item> -->
      </el-form>

      <!-- Data Table -->
      <el-table
        ref="tableRef"
        v-loading="loading"
        :data="sampleList"
        border
        stripe
        class="mt-15px"
        @select="handleRowSelect"
        @select-all="handleSelectAll"
        :row-key="row => row.id"
        max-height="60vh"
      >
        <el-table-column type="selection" width="55" align="center" reserve-selection />
        <el-table-column label="泄漏信号ID" prop="id" align="center" />
        <el-table-column label="泄漏文件名" prop="fileName" align="center" show-overflow-tooltip />
        <el-table-column label="传输介质" align="center" prop="medium">
          <template #default="scope">
            <span>{{ mediumDict.find(d => d.value === scope.row.medium)?.label }}</span>
          </template>
        </el-table-column>
        <!-- <el-table-column label="信号类型" align="center" prop="signalType">
          <template #default="scope">
            <span>{{ signalTypeDict.find(d => d.value === scope.row.signalType)?.label }}</span>
          </template>
        </el-table-column> -->
        <!-- <el-table-column label="特殊字段" align="center" prop="signalSpecialType" /> -->
        <el-table-column label="信号注入" align="center" prop="signalInject" />
        
        <el-table-column label="信号功率 (mW)" align="center">
          <template #default>
            <span v-if="uninjectedSampleInfo">
              {{ Math.pow(10, uninjectedSampleInfo.peakAmplitude / 10).toExponential(2) }}
            </span>
            <span v-else>--</span>
          </template>
        </el-table-column>

        <el-table-column label="噪声功率 (mW)" align="center">
          <template #default="{ row }">
            <span v-if="typeof injectedAmplitudes[row.id] === 'number'">
              {{ Math.pow(10, (injectedAmplitudes[row.id] as number) / 10).toExponential(2) }}
            </span>
            <span v-else>
              {{ injectedAmplitudes[row.id] || '--' }}
            </span>
          </template>
        </el-table-column>
<!--         
        <el-table-column label="计算用幅值 (dBm)" align="center">
          <template #default="{ row }">
            <span v-if="calculatedInjectedAmps[row.id] !== undefined && calculatedInjectedAmps[row.id] !== null">
              {{ calculatedInjectedAmps[row.id]?.toFixed(2) }}
            </span>
            <span v-else>--</span>
          </template>
        </el-table-column> -->
        
        <el-table-column label="信噪比 (dB)" align="center">
          <template #default="{ row }">
            <span v-if="typeof snrResults[row.id] === 'number'">
              {{ (snrResults[row.id] as number).toFixed(2) }} dB
            </span>
            <span v-else>
              {{ snrResults[row.id] || '--' }}
            </span>
          </template>
        </el-table-column>
      </el-table>

      <!-- Pagination -->
      <el-pagination
        class="mt-15px"
        :total="total"
        v-model:current-page="queryParams.pageNo"
        v-model:page-size="queryParams.pageSize"
        layout="total, sizes, prev, pager, next, jumper"
        @size-change="getList"
        @current-change="getList"
        :page-sizes="[10, 20, 50, 100]"
      />
    </div>
  </el-dialog>
</template>

<style scoped>
.mt-15px {
  margin-top: 15px;
}
.w-200px {
  width: 200px;
}
.w-220px {
  width: 220px;
}
.w-240px {
  width: 240px;
}
.w-350px {
  width: 350px;
}
.mr-5px {
  margin-right: 5px;
}
</style>

