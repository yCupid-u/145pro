<script setup lang="ts">
import { ref, reactive, onMounted, computed, watch, nextTick } from 'vue';
import { ElMessage, type FormInstance, type FormRules } from 'element-plus';
import { Loading, CircleCheck } from '@element-plus/icons-vue';
import * as echarts from 'echarts';

import SampleSelectDialog from './SampleSelectDialog.vue';
import SnrCalculationDialog from './SnrCalculationDialog.vue';
import CsvDataDialog from './CsvDataDialog.vue';

import { connectDevice, disconnectDevice, getCaptureStatus, startCapture } from '@/api/electric/capture';
import type { CaptureTaskCreateReqVO, CaptureTaskInfo as CaptureTaskResponse } from '@/api/electric/capture/types';
import { getIqDataForVisualization, getIqSamplePage, getIqSample } from '@/api/electric/6db';
import type { IqSampleRespVO } from '@/api/electric/6db';
import { getDictOptions } from '@/utils/dict';

// ===================== 类型定义 =====================
type SignalStatus = 'idle' | 'capturing' | 'completed' | 'failed';
interface SignalState {
  taskId: string;
  status: SignalStatus;
  progress: number;
  message: string;
  plotData: [number, number][];
}

interface MarkPoint {
  id: number;
  frequency: number;
  amplitude: number;
  label: string;
}

// ===================== 响应式状态与引用 =====================
const formRef = ref<FormInstance>();
const chartContainer1 = ref<HTMLElement | null>(null);
const chartContainer2 = ref<HTMLElement | null>(null);
let chartInstance1: echarts.ECharts | null = null;
let chartInstance2: echarts.ECharts | null = null;

const deviceStatus = reactive({
  type: 'info' as 'success' | 'danger' | 'info' | 'primary',
  text: '未连接',
});

const formData = reactive({
  centerFrequency: 10_000_000,
  sampleRate: 30_720_000,
  bandwidth: 5_000_000,
  durationS: 10,
  referenceLevel: -25,
  fileName: 'Capture_' + new Date().getTime(),
  medium: undefined as string | undefined,
  signalType: undefined as string | undefined,
  signalSpecialType: undefined as string | undefined,
  signalInject: undefined as string | undefined,
});

const formRules: FormRules = {
  fileName: [{ required: true, message: '文件名不能为空', trigger: 'blur' }],
  medium: [{ required: true, message: '信号传输介质不能为空', trigger: 'change' }],
  durationS: [{ required: true, message: '采集时长不能为空', trigger: 'blur' }],
};

const noSignalForm = reactive({ sampleId: null as number | null, fileName: '' });
const injectedSignalForm = reactive({ sampleId: null as number | null, fileName: '' });

const createSignalState = (): SignalState => ({
  taskId: '', status: 'idle', progress: 0, message: '等待采集...', plotData: [],
});

const signal1 = reactive(createSignalState());
const signal2 = reactive(createSignalState());
const comparisonInfo = reactive({ frequency: 0, amp1: 0, amp2: 0, diff: 0 });

const signal1MarkPoint = ref<MarkPoint | null>(null);
const signal2MarkPoint = ref<MarkPoint | null>(null);
const nextMarkId = ref(1);

const sampleSelectDialogRef = ref();
const snrDialogRef = ref();
const csvDataDialogRef = ref();
const currentSelectionTarget = ref<'noSignal' | 'injectedSignal' | null>(null);

const mediumDict = ref(getDictOptions('medium_type'));
const signalTypeDict = ref(getDictOptions('electric_type'));

// 【修复】在不改变变量名的前提下，扩展其类型以包含 plotData 和 medium
const uninjectedPeak = ref<{ id: number; peakAmplitude: number; fileName: string; plotData: [number, number][]; medium: string; } | null>(null);
const isCapturing = ref(false);

// ===================== 计算属性 =====================
const isConnected = computed(() => deviceStatus.type === 'success');
const isAnyCapturing = computed(() => signal1.status === 'capturing' || signal2.status === 'capturing');
const canStartSignal1 = computed(() => isConnected.value && !isAnyCapturing.value);
const canStartSignal2 = computed(() => isConnected.value && signal1.status === 'completed' && !isAnyCapturing.value);
const canCalculateSnr = computed(() => uninjectedPeak.value !== null);

// ===================== 静态数据/预设 =====================
const mediumPresets = {
  '串行通信线': { centerFrequency: 350000, bandwidth: 500000, sampleRate: 3.125e6, referenceLevel: -20, signalType: '指令控制报文' },
  '网线': { centerFrequency: 62500000, bandwidth: 4800000, sampleRate: 6.25e6, referenceLevel: -20, signalType: '数据报文信号' },
  '被复线': { centerFrequency: 195000000, bandwidth: 40000000, sampleRate: 50e6, referenceLevel: -30, signalType: '数据报文信号' },
  '视频线缆': { centerFrequency: 208000000, bandwidth: 10000000, sampleRate: 50000000, referenceLevel: -20, signalType: '视频图传信号' }
};

// 新增：定义传输介质到信号特有字段的映射
const signalSpecialTypeOptions = {
  '串行通信线': ['9600', '14400', '19200', '38400', '56000'],
  '网线': ['20%', '40%', '60%', '80%', '100%'],
  '被复线': ['音频', '图片'],
  '视频线缆': ['59hz', '60hz']
};

// 计算当前选中介质对应的信号特有字段选项
const currentSignalSpecialTypeOptions = computed(() => {
  const selectedOption = mediumDict.value.find(dict => dict.value === formData.medium);
  const mediumLabel = selectedOption ? selectedOption.label : '';
  return signalSpecialTypeOptions[mediumLabel] || [];
});

// ===================== 核心方法 (API调用, 数据处理) =====================
const sleep = (ms: number) => new Promise(resolve => setTimeout(resolve, ms));

async function findSampleMetadata(filename: string, retries = 5, delay = 1500): Promise<IqSampleRespVO> {
  for (let i = 0; i < retries; i++) {
    try {
      const pageResult = await getIqSamplePage({ pageNo: 1, pageSize: 1, fileName: filename });
      const metadata = pageResult.list?.[0];
      if (metadata?.id) return metadata;
    } catch (e) { console.error(`[调试] 查找元数据API调用失败，尝试次数 ${i + 1}`, e); }
    if (i < retries - 1) await sleep(delay);
  }
  throw new Error(`重试 ${retries} 次后，依然无法找到文件名为 "${filename}" 的元数据。`);
}

async function handleConnectDevice() {
  deviceStatus.type = 'primary'; deviceStatus.text = '连接中...';
  try {
    await connectDevice();
    deviceStatus.type = 'success'; deviceStatus.text = '已连接';
    ElMessage.success('设备连接成功');
  } catch (e) {
    deviceStatus.type = 'danger'; deviceStatus.text = '连接失败';
    ElMessage.error('设备连接失败');
  }
}

async function handleDisconnectDevice() {
  await disconnectDevice();
  deviceStatus.type = 'info'; deviceStatus.text = '未连接';
  ElMessage.info('设备已断开');
}

async function triggerCapture(isNoisy: boolean) {
  const valid = await formRef.value?.validate();
  if (!valid) {
    ElMessage.warning('请检查采集参数是否填写完整！');
    return;
  }
  handleStartCapture(isNoisy);
}

async function handleStartCapture(isNoisy: boolean) {
  const targetSignal = isNoisy ? signal2 : signal1;
  const suffix = isNoisy ? '_WithNoise' : '_NoNoise';
  const uniqueFileName = `${formData.fileName}_${new Date().getTime()}${suffix}`;
  Object.assign(targetSignal, createSignalState(), { status: 'capturing', message: '正在启动采集...' });
  const apiParams: CaptureTaskCreateReqVO = {
    center_freq: formData.centerFrequency,
    sample_rate: formData.sampleRate,
    bandwidth: formData.bandwidth,
    duration_s: formData.durationS,
    reference_level: formData.referenceLevel,
    filename: uniqueFileName,
    medium: formData.medium || '',
    signal_type: formData.signalType || '',
    signal_special_type: formData.signalSpecialType || '',
    signal_inject: isNoisy ? formData.signalInject : '无',
  };
  try {
    const taskInfo = await startCapture(apiParams);
    if (!taskInfo?.task_id) throw new Error('后端未返回有效的任务ID');
    targetSignal.taskId = taskInfo.task_id;
    targetSignal.message = '采集中...';
    pollCaptureStatus(targetSignal, apiParams.filename);
  } catch (error: any) {
    targetSignal.status = 'failed';
    targetSignal.message = `启动失败: ${error.message}`;
  }
}

function pollCaptureStatus(targetSignal: SignalState, filename: string) {
  const intervalId = setInterval(async () => {
    if (!targetSignal.taskId) { clearInterval(intervalId); return; }
    try {
      const statusInfo = await getCaptureStatus(targetSignal.taskId);
      targetSignal.progress = statusInfo.progress;
      if (statusInfo.status === 'completed') {
        clearInterval(intervalId);
        targetSignal.message = '采集完成，处理数据中...';
        await processAndDrawData(targetSignal, filename);
      } else if (statusInfo.status === 'failed' || statusInfo.status === 'stopped') {
        throw new Error(statusInfo.message || '未知采集错误');
      }
    } catch (error: any) {
      clearInterval(intervalId);
      targetSignal.status = 'failed';
      targetSignal.message = `轮询或处理失败: ${error.message}`;
    }
  }, 2000);
}

async function processAndDrawData(targetSignal: SignalState, filename: string) {
  try {
    targetSignal.message = '查找样本文件...';
    const metadata = await findSampleMetadata(filename);
    targetSignal.message = '获取FFT数据...';
    const iqData = await getIqDataForVisualization(metadata.id);
    if (!iqData?.fftMagnitudeDb?.length) throw new Error("未能获取有效的FFT数据。");
    const plotData = mapFftToChartData(iqData.fftMagnitudeDb, metadata.centerFrequency, metadata.bandwidth);
    if (plotData.length === 0) throw new Error('处理后的绘图数据为空！');
    targetSignal.plotData = plotData;
    targetSignal.status = 'completed';
    targetSignal.message = '图表加载完成';
    if (targetSignal === signal1) {
      const peak = findPeak(plotData);
      if (peak) {
        // 【修复】在 uninjectedPeak 对象中存入 plotData 和 medium
        uninjectedPeak.value = { 
          id: metadata.id, 
          peakAmplitude: peak[1], 
          fileName: metadata.fileName,
          plotData: plotData,
          medium: metadata.medium // 确保 medium 被传递
        };
        addMarkPoint(peak[0], peak[1], 'signal1');
      }
    }
  } catch (e: any) {
    targetSignal.status = 'failed';
    targetSignal.message = `数据处理失败: ${e.message}`;
    if (targetSignal === signal1) uninjectedPeak.value = null;
  }
}

async function loadDataFromSample(type: 'noSignal' | 'injectedSignal') {
  const form = type === 'noSignal' ? noSignalForm : injectedSignalForm;
  const targetSignal = type === 'noSignal' ? signal1 : signal2;
  if (!form.sampleId) return;
  Object.assign(targetSignal, createSignalState(), { status: 'capturing', message: '加载样本数据...' });
  try {
    const sampleInfo = await getIqSample(form.sampleId);
    const iqData = await getIqDataForVisualization(form.sampleId);
    if (!iqData?.fftMagnitudeDb?.length) throw new Error("未能获取有效的FFT数据。");
    const plotData = mapFftToChartData(iqData.fftMagnitudeDb, sampleInfo.centerFrequency, sampleInfo.bandwidth);
    if (plotData.length === 0) throw new Error('处理后的绘图数据为空！');
    targetSignal.plotData = plotData;
    targetSignal.status = 'completed';
    targetSignal.message = '图表加载完成';
    ElMessage.success(`样本 ${form.fileName} 加载成功！`);
    if (type === 'noSignal' && form.sampleId) {
      const peak = findPeak(targetSignal.plotData);
      if (peak) {
        // 【修复】在 uninjectedPeak 对象中存入 plotData 和 medium
        uninjectedPeak.value = { 
          id: form.sampleId, 
          peakAmplitude: peak[1], 
          fileName: form.fileName, 
          plotData: targetSignal.plotData,
          medium: sampleInfo.medium // 确保 medium 被传递
        };
        addMarkPoint(peak[0], peak[1], 'signal1');
      }
    }
  } catch (e: any) {
    targetSignal.status = 'failed';
    targetSignal.message = `数据处理失败: ${e.message}`;
    if (type === 'noSignal') uninjectedPeak.value = null;
  }
}

function findPeak(plotData: [number, number][]): [number, number] | null {
  if (!plotData || plotData.length === 0) return null;
  return plotData.reduce((max, point) => point[1] > max[1] ? point : max, plotData[0]);
}

function mapFftToChartData(fftDb: number[], centerFreqHz: number, bandwidthHz: number): [number, number][] {
  if (!fftDb || fftDb.length === 0) return [];
  const N = fftDb.length;
  const freqStep = bandwidthHz / N;
  const startFreq = centerFreqHz - bandwidthHz / 2;
  return fftDb.map((magnitude, i) => [startFreq + i * freqStep, magnitude]);
}

// ===================== UI 相关方法 (图表, 弹窗) =====================
function getStatusTagType(status: SignalStatus): 'success' | 'warning' | 'danger' | 'info' {
  const map: Record<SignalStatus, 'success' | 'warning' | 'danger' | 'info'> = { completed: 'success', capturing: 'warning', failed: 'danger', idle: 'info' };
  return map[status] || 'info';
}

function addMarkPoint(frequency: number, amplitude: number, chartType: 'signal1' | 'signal2') {
  const newMark: MarkPoint = {
    id: nextMarkId.value++,
    frequency,
    amplitude,
    label: chartType === 'signal1' ? 'A' : 'B'
  };
  
  if (chartType === 'signal1') {
    const isReplacing = signal1MarkPoint.value !== null;
    signal1MarkPoint.value = newMark;
    ElMessage.success(`已${isReplacing ? '更新' : '设置'} Mark点A: ${(frequency / 1e6).toFixed(3)} MHz`);
  } else {
    const isReplacing = signal2MarkPoint.value !== null;
    signal2MarkPoint.value = newMark;
    ElMessage.success(`已${isReplacing ? '更新' : '设置'} Mark点B: ${(frequency / 1e6).toFixed(3)} MHz`);
  }
  updateChartMarkPoints();
}

function removeMarkPoint(chartType: 'signal1' | 'signal2') {
  if (chartType === 'signal1') {
    signal1MarkPoint.value = null;
    ElMessage.info('已删除Mark点A');
  } else {
    signal2MarkPoint.value = null;
    ElMessage.info('已删除Mark点B');
  }
  updateChartMarkPoints();
}

function clearMarkPointB() {
  signal2MarkPoint.value = null;
  updateChartMarkPoints();
  ElMessage.info('已清除Mark点B');
}

function updateChartMarkPoints() {
  if (!chartInstance1 || !chartInstance2) return;
  const createMarkPointOption = (mark: MarkPoint | null, color: string) => {
    return mark ? [{
      coord: [mark.frequency, mark.amplitude], name: mark.label, itemStyle: { color },
      label: { show: true, position: 'top', formatter: `${mark.label}\n${mark.amplitude.toFixed(2)} dBm`, color: '#fff', backgroundColor: color, borderRadius: 4, padding: [4, 8] }
    }] : [];
  };
  chartInstance1.setOption({ series: [{ markPoint: { data: createMarkPointOption(signal1MarkPoint.value, '#5470c6'), symbol: 'pin', symbolSize: 50 } }] });
  chartInstance2.setOption({ series: [{ markPoint: { data: createMarkPointOption(signal2MarkPoint.value, '#91cc75'), symbol: 'pin', symbolSize: 50 } }] });
}

function findAmplitudeAtFrequency(data: [number, number][], freq: number): number {
  if (!data || data.length === 0) return -Infinity;
  let closestPoint = data[0];
  let minDiff = Math.abs(data[0][0] - freq);
  for (let i = 1; i < data.length; i++) {
    const diff = Math.abs(data[i][0] - freq);
    if (diff < minDiff) { minDiff = diff; closestPoint = data[i]; }
  }
  return closestPoint[1];
}

function getChartOption(signalName: string): echarts.EChartsOption {
  const color = signalName.includes('1') ? '#5470c6' : '#91cc75';
  return {
    grid: { left: '60px', right: '30px', bottom: '80px', top: '40px' },
    tooltip: { 
      trigger: 'axis', axisPointer: { type: 'cross' },
      formatter: (params: any) => {
        if (!params || params.length === 0) return '';
        const point = params[0];
        return `频率: ${(point.data[0] / 1e6).toFixed(3)} MHz<br/>幅度: ${point.data[1].toFixed(2)} dBm`;
      }
    },
    xAxis: { type: 'value', name: '频率 (MHz)', nameLocation: 'middle', nameGap: 35, axisLabel: { formatter: (value: number) => `${(value / 1e6).toFixed(1)}` } },
    yAxis: { type: 'value', name: '幅度 (dBm)', nameLocation: 'middle', nameGap: 50, scale: false },
    series: [{ type: 'line', name: signalName, showSymbol: false, data: [], lineStyle: { color, width: 1.5 } }],
    dataZoom: [{ type: 'inside', filterMode: 'none' }, { type: 'slider', height: 20, bottom: 15, filterMode: 'none' }],
  };
}

function initCharts() {
  if (!chartContainer1.value || !chartContainer2.value) return;
  chartInstance1 = echarts.init(chartContainer1.value);
  chartInstance2 = echarts.init(chartContainer2.value);
  chartInstance1.setOption(getChartOption('信号1'));
  chartInstance2.setOption(getChartOption('信号2'));
  echarts.connect([chartInstance1, chartInstance2]);

  const clickHandlerForSignal2 = (params: any) => {
    if (!params.event) return;
    const pointInPixel = [params.event.offsetX, params.event.offsetY];
    if (chartInstance2 && chartInstance2.containPixel('grid', pointInPixel)) {
      const pointInGrid = chartInstance2.convertFromPixel('grid', pointInPixel);
      const frequency = pointInGrid[0];
      if (signal2.plotData.length > 0) {
        const amplitude = findAmplitudeAtFrequency(signal2.plotData, frequency);
        addMarkPoint(frequency, amplitude, 'signal2');
      }
    }
  };

  chartInstance2.on('click', clickHandlerForSignal2);

  const updateHoverPreview = (params: any) => {
    try {
      if (!params.event) return;
      const pointInPixel = [params.event.offsetX, params.event.offsetY];
      if (chartInstance1?.containPixel('grid', pointInPixel)) {
        const pointInGrid = chartInstance1.convertFromPixel('grid', pointInPixel);
        const frequency = pointInGrid[0];
        
        if (signal1.plotData.length > 0 && signal2.plotData.length > 0) {
          comparisonInfo.frequency = frequency;
          comparisonInfo.amp1 = findAmplitudeAtFrequency(signal1.plotData, frequency);
          comparisonInfo.amp2 = findAmplitudeAtFrequency(signal2.plotData, frequency);
          comparisonInfo.diff = comparisonInfo.amp2 - comparisonInfo.amp1;
        }
      }
    } catch (error) {
      /* 保持静默 */
    }
  };

  chartInstance1.on('mousemove', updateHoverPreview);
  chartInstance2.on('mousemove', updateHoverPreview);
}

function openSampleSelectDialog(target: 'noSignal' | 'injectedSignal') {
  currentSelectionTarget.value = target;
  sampleSelectDialogRef.value?.open();
}

async function onSampleSelected(sample: IqSampleRespVO) {
  if (currentSelectionTarget.value) {
    const target = currentSelectionTarget.value;
    const form = target === 'noSignal' ? noSignalForm : injectedSignalForm;
    form.sampleId = sample.id;
    form.fileName = sample.fileName;
    if (target === 'noSignal') {
        injectedSignalForm.sampleId = null;
        injectedSignalForm.fileName = '';
        signal2.plotData = [];
        uninjectedPeak.value = null;
        signal1MarkPoint.value = null;
        signal2MarkPoint.value = null;
    }
    await loadDataFromSample(target);
  }
}

function openSnrDialog() {
    if (uninjectedPeak.value) {
      snrDialogRef.value?.open(uninjectedPeak.value);
    } else {
      ElMessage.error('请先选择一个有效的未注入信号并等待其加载完成！');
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
  
  // 新增：根据选择的传输介质自动填充信号特有字段
  const specialTypeOptions = signalSpecialTypeOptions[presetKey];
  if (specialTypeOptions && specialTypeOptions.length > 0) {
    formData.signalSpecialType = specialTypeOptions[0]; // 默认选择第一个选项
  } else {
    formData.signalSpecialType = undefined; // 如果没有对应的选项，则清空
  }
}

// ===================== Watchers & Lifecycle Hooks =====================
watch(() => signal1.plotData, (newData) => {
  if (chartInstance1) {
    chartInstance1.setOption({ series: [{ data: newData }] });
  }
});

watch(() => signal2.plotData, (newData) => {
  if (chartInstance2) {
    chartInstance2.setOption({ series: [{ data: newData }] });
  }
});

onMounted(() => {
  nextTick(initCharts);
  window.addEventListener('resize', () => {
    chartInstance1?.resize();
    chartInstance2?.resize();
  });
});
</script>

<template>
  <div class="p-4">
    <el-row :gutter="20">
      <!-- 左侧：控制与参数配置 -->
      <el-col :span="9">
        <!-- 设备状态与控制 -->
        <el-card class="mb-4">
          <template #header><div class="card-header"><span>设备状态与控制</span></div></template>
          <div class="toolbar">
            <div class="device-status">
              <el-tag :type="deviceStatus.type" size="large">{{ deviceStatus.text }}</el-tag>
              <el-button type="primary" size="small" :disabled="isConnected" @click="handleConnectDevice">连接设备</el-button>
              <el-button type="danger" size="small" :disabled="!isConnected" @click="handleDisconnectDevice">断开设备</el-button>
            </div>
          </div>
        </el-card>

        <!-- 采集参数配置 -->
        <el-card class="mb-4">
          <template #header><div class="card-header"><span>采集参数配置</span></div></template>
          <el-form ref="formRef" :model="formData" :rules="formRules" label-width="120px">
            <el-form-item label="信号传输介质" prop="medium">
              <el-select v-model="formData.medium" :disabled="isAnyCapturing" placeholder="请选择" class="w-full" @change="handleMediumChange">
                <el-option v-for="dict in mediumDict" :key="dict.value" :label="dict.label" :value="dict.value" />
              </el-select>
            </el-form-item>
            <el-form-item label="采集时长 (秒)" prop="durationS">
              <el-input-number v-model="formData.durationS" :disabled="isAnyCapturing" class="w-full" :min="1" />
            </el-form-item>
            <el-form-item label="文件名" prop="fileName">
              <el-input v-model="formData.fileName" :disabled="isAnyCapturing" placeholder="用于生成唯一文件名" class="w-full"/>
            </el-form-item>
            <el-form-item label="采样率 (Hz)" prop="sampleRate">
              <el-input-number v-model="formData.sampleRate" :disabled="isAnyCapturing" class="w-full" :controls="false" />
            </el-form-item>
            <el-form-item label="中心频率 (Hz)" prop="centerFrequency">
              <el-input-number v-model="formData.centerFrequency" :disabled="isAnyCapturing" class="w-full" :controls="false" />
            </el-form-item>
            <el-form-item label="带宽 (Hz)" prop="bandwidth">
              <el-input-number v-model="formData.bandwidth" :disabled="isAnyCapturing" class="w-full" :controls="false" />
            </el-form-item>
            <el-form-item label="信号特殊类型" prop="signalSpecialType">
              <el-select 
                v-model="formData.signalSpecialType" 
                :disabled="isAnyCapturing" 
                placeholder="请先选择传输介质" 
                class="w-full" 
                clearable
              >
                <el-option 
                  v-for="option in currentSignalSpecialTypeOptions" 
                  :key="option" 
                  :label="option" 
                  :value="option" 
                />
              </el-select>
            </el-form-item>
            <el-form-item label="信号类型" prop="signalType">
              <el-select v-model="formData.signalType" :disabled="isAnyCapturing" placeholder="请选择" class="w-full">
                <el-option v-for="dict in signalTypeDict" :key="dict.value" :label="dict.label" :value="dict.value" />
              </el-select>
            </el-form-item>
            <!-- <el-form-item label="信号特殊类型" prop="signalSpecialType">
              <el-input v-model="formData.signalSpecialType" :disabled="isAnyCapturing" placeholder="可选" class="w-full" clearable />
            </el-form-item> -->
            <el-form-item label="信号注入" prop="signalInject">
              <el-select v-model="formData.signalInject" :disabled="isCapturing" placeholder="请选择是否注入信号" class="w-full">
                <el-option label="无" value="无" />
                <el-option label="注入电磁背景信号" value="注入电磁背景信号" />
              </el-select>
            </el-form-item>
            <el-form-item>
              <div class="control-buttons">
                <el-button type="success" :disabled="!canStartSignal1" @click="triggerCapture(false)">
                  <el-icon><CircleCheck /></el-icon> 采集未注入信号
                </el-button>
                <el-button type="warning" :disabled="!canStartSignal1" @click="triggerCapture(true)">
                  <el-icon><Loading /></el-icon> 采集注入信号
                </el-button>
              </div>
            </el-form-item>
          </el-form>
        </el-card>
      </el-col>

      <!-- 右侧：数据加载与展示 -->
      <el-col :span="15">
        <!-- 从样本库加载 -->
        <el-card class="box-card sample-loader">
          <template #header>
            <div class="card-header">
              <span>从样本库加载</span>
              <el-button type="primary" size="large" @click="openSnrDialog" :disabled="!canCalculateSnr">计算信噪比</el-button>
            </div>
          </template>
          <div class="sample-forms">
            <el-form :model="noSignalForm" label-width="100px" class="sample-form-item">
              <el-form-item label="未注入信号" prop="fileName">
                <el-input v-model="noSignalForm.fileName" disabled placeholder="请选择样本">
                  <template #append><el-button @click="openSampleSelectDialog('noSignal')">选择</el-button></template>
                </el-input>
              </el-form-item>
            </el-form>
            <el-form :model="injectedSignalForm" label-width="100px" class="sample-form-item">
              <el-form-item label="注入信号" prop="fileName">
                <el-input v-model="injectedSignalForm.fileName" disabled placeholder="请选择样本">
                  <template #append><el-button @click="openSampleSelectDialog('injectedSignal')">选择</el-button></template>
                </el-input>
              </el-form-item>
            </el-form>
          </div>
        </el-card>
        
        <!-- Mark点管理 -->
        <div v-if="signal1.plotData.length > 0 || signal2.plotData.length > 0" class="mark-management">
          <div class="mark-header">
            <div class="mark-title">
              <span class="title-text">Mark点管理</span>
              <span class="title-hint">点击上图设置A点，点击下图设置B点</span>
            </div>
            <div class="mark-controls">
              <el-button type="danger" size="small" :disabled="!signal2MarkPoint" @click="clearMarkPointB">
                清除注入信号标记点
              </el-button>
            </div>
          </div>
          <div class="hover-preview" v-if="signal1.plotData.length > 0 && signal2.plotData.length > 0">
            <span class="preview-label">预览频率:</span><span class="preview-value">{{ (comparisonInfo.frequency / 1e6).toFixed(3) }} MHz</span>
            <span class="preview-label">未注入:</span><span class="preview-value">{{ comparisonInfo.amp1.toFixed(2) }} dBm</span>
            <span class="preview-label">注入:</span><span class="preview-value">{{ comparisonInfo.amp2.toFixed(2) }} dBm</span>
            <span class="preview-label">差值:</span><span class="preview-value">{{ comparisonInfo.diff > 0 ? '+' : '' }}{{ comparisonInfo.diff.toFixed(2) }} dBm</span>
          </div>
          <div class="mark-list" v-if="signal1MarkPoint || signal2MarkPoint">
            <div v-if="signal1MarkPoint" class="mark-item signal1-mark">
              <div class="mark-info">
                <span class="mark-id">{{ signal1MarkPoint.label }}</span><span class="mark-signal">未注入信号</span>
                <span class="mark-freq">{{ (signal1MarkPoint.frequency / 1e6).toFixed(3) }} MHz</span><span class="mark-amp">{{ signal1MarkPoint.amplitude.toFixed(2) }} dBm</span>
              </div>
              <el-button type="danger" size="small" text @click="removeMarkPoint('signal1')">删除</el-button>
            </div>
            <div v-if="signal2MarkPoint" class="mark-item signal2-mark">
              <div class="mark-info">
                <span class="mark-id">{{ signal2MarkPoint.label }}</span><span class="mark-signal">注入信号</span>
                <span class="mark-freq">{{ (signal2MarkPoint.frequency / 1e6).toFixed(3) }} MHz</span><span class="mark-amp">{{ signal2MarkPoint.amplitude.toFixed(2) }} dBm</span>
              </div>
              <el-button type="danger" size="small" text @click="removeMarkPoint('signal2')">删除</el-button>
            </div>
          </div>
          <div v-else class="no-marks"><span>暂无Mark点，点击上图设置A点，点击下图设置B点</span></div>
        </div>

        <!-- 信号状态栏 -->
        <div class="signal-status-bar">
          <div class="signal-status-item">
            <span class="status-label">未注入信号状态:</span><el-tag :type="getStatusTagType(signal1.status)" size="small">{{ signal1.message }}</el-tag>
            <el-progress v-if="signal1.status === 'capturing'" :percentage="signal1.progress" :stroke-width="8" class="inline-progress" />
          </div>
          <div class="signal-status-item">
            <span class="status-label">注入信号状态:</span><el-tag :type="getStatusTagType(signal2.status)" size="small">{{ signal2.message }}</el-tag>
            <el-progress v-if="signal2.status === 'capturing'" :percentage="signal2.progress" :stroke-width="8" class="inline-progress" />
          </div>
        </div>

        <!-- 图表展示区域 -->
        <div class="charts-main-container">
          <div class="chart-section">
            <div class="chart-header"><h3>未注入信号 (基准)</h3></div>
            <div ref="chartContainer1" class="chart-container"></div>
          </div>
          <div class="chart-section">
            <div class="chart-header"><h3>注入信号 (对比)</h3></div>
            <div ref="chartContainer2" class="chart-container"></div>
          </div>
        </div>
      </el-col>
    </el-row>

    <!-- 弹窗组件 -->
    <SampleSelectDialog ref="sampleSelectDialogRef" @selected="onSampleSelected" />
    <SnrCalculationDialog ref="snrDialogRef" />
    <CsvDataDialog ref="csvDataDialogRef" />
  </div>
</template>

<style scoped lang="scss">
.p-4 { padding: 1.5rem; }
.w-full { width: 100%; }
.mb-4 { margin-bottom: 1.5rem; }

.toolbar {
  .device-status {
    display: flex;
    align-items: center;
    gap: 10px;
  }
}
.control-buttons {
  display: flex;
  gap: 10px;
}
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-weight: bold;
}
.sample-loader, .mark-management, .signal-status-bar, .charts-main-container {
  margin-bottom: 1.5rem;
}
.sample-forms {
  display: flex;
  gap: 20px;
  .sample-form-item {
    flex: 1;
  }
}
.mark-management {
  padding: 15px;
  background-color: #fff;
  border-radius: 4px;
}
.mark-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}
.mark-title {
  .title-text { font-weight: bold; font-size: 16px; }
  .title-hint { margin-left: 10px; font-size: 12px; color: #999; }
}
.hover-preview {
  display: flex;
  align-items: center;
  gap: 15px;
  padding: 8px;
  background-color: #f5f7fa;
  border-radius: 4px;
  margin-bottom: 10px;
  font-size: 13px;
  .preview-label { color: #606266; }
  .preview-value { font-weight: bold; }
}
.mark-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.mark-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 12px;
  border-radius: 4px;
  &.signal1-mark { background-color: #eef2ff; border-left: 4px solid #5470c6; }
  &.signal2-mark { background-color: #f0f9eb; border-left: 4px solid #91cc75; }
}
.mark-info {
  display: flex;
  align-items: center;
  gap: 15px;
  font-size: 14px;
}
.mark-id {
  font-weight: bold;
  font-size: 16px;
  padding: 2px 8px;
  border-radius: 50%;
  color: #fff;
}
.signal1-mark .mark-id { background-color: #5470c6; }
.signal2-mark .mark-id { background-color: #91cc75; }
.no-marks {
  text-align: center;
  color: #999;
  padding: 20px;
}
.signal-status-bar {
  display: flex;
  justify-content: space-around;
  padding: 10px;
  background-color: #fff;
  border-radius: 4px;
}
.signal-status-item {
  display: flex;
  align-items: center;
  gap: 10px;
}
.inline-progress {
  width: 150px;
}
.charts-main-container {
  display: flex;
  flex-direction: column;
  gap: 15px;
}
.chart-section {
  background-color: #fff;
  padding: 15px;
  border-radius: 4px;
}
.chart-header {
  margin-bottom: 10px;
  h3 { margin: 0; font-size: 18px; }
}
.chart-container {
  width: 100%;
  height: 350px;
}
</style>

