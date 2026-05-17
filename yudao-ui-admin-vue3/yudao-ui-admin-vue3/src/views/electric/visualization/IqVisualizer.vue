<template>
  <Dialog title="IQ样本可视化" v-model="dialogVisible" width="80%" top="5vh" @close="onDialogClose">
    <div class="control-panel">
      <el-button @click="toggleVisualization" :type="isRunning ? 'warning' : 'primary'">
        <Icon :icon="isRunning ? 'ep:video-pause' : 'ep:video-play'" class="mr-5px" />
        {{ getButtonText() }}
      </el-button>
      <div class="speed-control">
        <span class="el-form-item__label">播放速度(帧/s):</span>
        <el-slider v-model="playbackFPS" :min="1" :max="30" :step="1" show-input size="small" style="width: 220px" />
      </div>
      <div class="status-label">状态: {{ statusText }}</div>
      <div class="waterfall-depth-control">
        <span class="el-form-item__label">瀑布深度(帧):</span>
        <el-slider v-model="waterfallMaxLines" :min="50" :max="500" :step="50" show-input size="small" style="width: 180px" />
      </div>
    </div>

    <div class="progress-bar-container">
      <el-slider
        v-model="currentProgress"
        :max="100"
        :step="0.1"
        :disabled="isRunning"
        @change="handleSeek"
        :format-tooltip="formatProgressTooltip"
      />
    </div>

    <div class="chart-grid">
      <div class="chart-container">
        <div class="chart-title">时域图 (电压)</div>
        <canvas ref="timeDomainCanvasRef"></canvas>
      </div>
      <div class="chart-container">
        <div class="chart-title">实时频谱图</div>
        <canvas ref="spectrumCanvasRef"></canvas>
      </div>
      <div class="chart-container waterfall-full-width">
        <div class="chart-title">历史瀑布图</div>
        <canvas ref="waterfallCanvasRef"></canvas>
      </div>
    </div>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, nextTick, computed, reactive } from 'vue'
import { IqSampleVO } from '@/api/electric/iqSample'
import { IqDataVO } from '@/api/electric/6db'
import request from '@/config/axios'

// defineOptions({ name: 'IqVisualizer' })

const message = useMessage()

// --- 对话框与状态控制 ---
const dialogVisible = ref(false)
const isRunning = ref(false)
const isFinished = ref(false)
const statusText = ref('未开始')
const playbackFPS = ref(10)
const playbackInterval = computed(() => 1000 / playbackFPS.value)
let animationFrameId: number | null = null
let lastFrameTime = 0

// --- 数据与画布 ---
const iqSampleInfo = ref<IqSampleVO | null>(null)
const currentOffset = ref<number>(0)
const timeDomainCanvasRef = ref<HTMLCanvasElement | null>(null)
const spectrumCanvasRef = ref<HTMLCanvasElement | null>(null)
const waterfallCanvasRef = ref<HTMLCanvasElement | null>(null)
let tdCtx: CanvasRenderingContext2D | null = null
let spCtx: CanvasRenderingContext2D | null = null
let wfCtx: CanvasRenderingContext2D | null = null

// --- 进度条相关 ---
const bytesPerSample = 8 // I (float) + Q (float) = 4 + 4 = 8 bytes
const FFT_SIZE = 4096
const totalBytes = computed(() => {
  if (!iqSampleInfo.value || !iqSampleInfo.value.samplesPerCapture) return 0
  return iqSampleInfo.value.samplesPerCapture * bytesPerSample
})
const currentProgress = ref(0)

const formatProgressTooltip = (val: number) => {
  if (totalBytes.value === 0) return '0%'
  const currentBytes = (val / 100) * totalBytes.value
  const totalMB = (totalBytes.value / (1024 * 1024)).toFixed(2)
  const currentMB = (currentBytes / (1024 * 1024)).toFixed(2)
  return `${val.toFixed(1)}% (${currentMB}MB / ${totalMB}MB)`
}

// --- 瀑布图历史数据与深度控制 ---
const waterfallHistory = reactive<number[][]>([])
const waterfallMaxLines = ref(200)

// 创建用于可视化的IQ数据获取函数
const getIqDataWithOffset = async (id: number, offset: number): Promise<IqDataVO> => {
  return await request.get({ url: '/electric/iq-data/visualize', params: { id, offset } })
}

/** 打开弹窗 */
const open = async (iqSample: IqSampleVO) => {
  console.log('打开可视化弹窗，接收到的样本信息:', JSON.parse(JSON.stringify(iqSample)))
  iqSampleInfo.value = iqSample
  dialogVisible.value = true
  statusText.value = `已加载样本: ${iqSample.fileName}`
  await nextTick()
  initCanvases()
  await fetchAndDrawFrame(currentOffset.value)
}
defineExpose({ open })

/** 初始化画布 */
const initCanvases = () => {
  if (animationFrameId) cancelAnimationFrame(animationFrameId)
  animationFrameId = null
  isRunning.value = false
  isFinished.value = false
  waterfallHistory.splice(0)

  const setupCanvas = (ref, contextVar, title) => {
    if (ref.value) {
      const ctx = ref.value.getContext('2d')
      const container = ref.value.parentElement!
      ref.value.width = container.clientWidth
      ref.value.height = container.clientHeight - 30
      clearCanvas(ctx, ref.value, title)
      return ctx
    }
    return null
  }

  tdCtx = setupCanvas(timeDomainCanvasRef, tdCtx, '时域图 (电压)')
  spCtx = setupCanvas(spectrumCanvasRef, spCtx, '实时频谱图')
  wfCtx = setupCanvas(waterfallCanvasRef, wfCtx, '历史瀑布图')
}

const clearCanvas = (ctx, canvas, text) => {
  if (!ctx || !canvas) return
  ctx.fillStyle = '#000000'
  ctx.fillRect(0, 0, canvas.width, canvas.height)
  ctx.fillStyle = '#FFFFFF'
  ctx.font = '16px Arial'
  ctx.textAlign = 'center'
  ctx.fillText(text, canvas.width / 2, canvas.height / 2)
}

/** 控制可视化 */
const toggleVisualization = () => {
  if (isFinished.value) {
    resetVisualization()
    isRunning.value = true
    statusText.value = '运行中...'
    lastFrameTime = 0
    animationFrameId = requestAnimationFrame(visualizationLoop)
  } else {
    isRunning.value = !isRunning.value
    if (isRunning.value) {
      statusText.value = '运行中...'
      lastFrameTime = performance.now()
      animationFrameId = requestAnimationFrame(visualizationLoop)
    } else {
      statusText.value = '已暂停'
      if (animationFrameId) cancelAnimationFrame(animationFrameId)
    }
  }
}

const getButtonText = () => {
  if (isFinished.value) return '重置并播放'
  return isRunning.value ? '暂停' : '开始'
}

/** 重置 */
const resetVisualization = () => {
  isRunning.value = false
  isFinished.value = false
  currentOffset.value = 0
  currentProgress.value = 0
  statusText.value = '已重置, 等待开始'
  if (animationFrameId) cancelAnimationFrame(animationFrameId)
  animationFrameId = null
  waterfallHistory.splice(0)
  initCanvases()
  nextTick(() => fetchAndDrawFrame(currentOffset.value))
}

/** 关闭对话框时确保停止 */
const onDialogClose = () => {
  if (animationFrameId) cancelAnimationFrame(animationFrameId)
  animationFrameId = null
  resetVisualization()
}

/** 可视化循环 */
const visualizationLoop = async (timestamp: number) => {
  if (!isRunning.value) return

  if (timestamp - lastFrameTime >= playbackInterval.value) {
    lastFrameTime = timestamp
    await fetchAndDrawFrame(currentOffset.value)
  }

  if (isRunning.value && !isFinished.value) {
    animationFrameId = requestAnimationFrame(visualizationLoop)
  } else if (isFinished.value) {
    if (animationFrameId) cancelAnimationFrame(animationFrameId)
    animationFrameId = null
    statusText.value = '播放完成'
    currentProgress.value = 100
  }
}

/** 处理进度条拖动 */
const handleSeek = async (progress: number) => {
  if (isRunning.value || totalBytes.value === 0) return
  const newOffset = Math.floor((progress / 100) * totalBytes.value)
  currentOffset.value = newOffset
  isFinished.value = false
  statusText.value = '已暂停'
  waterfallHistory.splice(0)
  await fetchAndDrawFrame(newOffset)
}

/**
 * 将I/Q数据转换为电压(mV)。
 * 参考公式: V_mV = sqrt((I^2 + Q^2) / scaleFactor * impedance)
 * @param iData I分量数组
 * @param qData Q分量数组
 * @returns 电压值数组 (mV)
 */
const convertIqToVoltage = (iData: number[], qData: number[]): number[] => {
  if (!iqSampleInfo.value || typeof iqSampleInfo.value.scaleFactor !== 'number') {
    console.error('转换电压失败: scaleFactor 无效或未提供。')
    // 返回一个零数组以避免绘图时出错
    return new Array(iData.length).fill(0)
  }

  const scaleFactor = iqSampleInfo.value.scaleFactor
  const impedanceOhm = 50.0 // 标准阻抗
  const voltageData: number[] = []

  for (let i = 0; i < iData.length; i++) {
    const iVal = iData[i]
    const qVal = qData[i]
    // 根据公式计算功率和电压
    const powerMw = (iVal * iVal + qVal * qVal) / scaleFactor
    const voltageMv = Math.sqrt(powerMw * impedanceOhm)
    voltageData.push(voltageMv)
  }
  return voltageData
}

/** 提取获取和绘制单帧的逻辑 */
const fetchAndDrawFrame = async (offset: number) => {
  // 添加空值检查
  if (!iqSampleInfo.value || !iqSampleInfo.value.id) {
    console.warn('fetchAndDrawFrame: iqSampleInfo 未初始化或无效')
    return
  }

  let data: IqDataVO | null = null
  try {
    data = await getIqDataWithOffset(iqSampleInfo.value.id, offset)
  } catch (error) {
    message.error('获取数据失败')
    console.error('Fetch frame error:', error)
    isRunning.value = false
    statusText.value = '错误'
    return
  }

  if (!data || data.isEndOfFile || !data.idata?.length || !data.qdata?.length || !data.fftMagnitudeDb?.length) {
    if (isRunning.value) {
      isFinished.value = true
      isRunning.value = false
      statusText.value = '播放完成'
      currentProgress.value = 100
    }
    return
  }

  currentOffset.value = data.nextOffset
  if (totalBytes.value > 0) {
    currentProgress.value = (currentOffset.value / totalBytes.value) * 100
  }

  // --- 修改：将 I/Q 数据转换为电压 ---
  const voltageData = convertIqToVoltage(data.idata, data.qdata)

  drawTimeDomain(voltageData) // 修改：传入转换后的电压数据
  drawSpectrum(data.fftMagnitudeDb)

  waterfallHistory.push(data.fftMagnitudeDb)
  if (waterfallHistory.length > waterfallMaxLines.value) {
    waterfallHistory.shift()
  }
  drawWaterfall()
}

/** 绘制时域图 (电压) */
const drawTimeDomain = (voltageData: number[]) => {
  const canvas = timeDomainCanvasRef.value
  const ctx = tdCtx
  if (!canvas || !ctx || !iqSampleInfo.value) return

  const sampleRate = iqSampleInfo.value.sampleRate
  if (!sampleRate || sampleRate <= 0) {
    console.warn('时域图绘制失败: 无效的 sampleRate。', sampleRate)
    clearCanvas(ctx, canvas, '时域图 (错误: 采样率无效)')
    return
  }

  const margin = { top: 20, right: 20, bottom: 40, left: 60 }
  const w = canvas.width
  const h = canvas.height
  const plotW = w - margin.left - margin.right
  const plotH = h - margin.top - margin.bottom

  ctx.fillStyle = '#000000'
  ctx.fillRect(0, 0, w, h)
  ctx.lineWidth = 1

  // 找到电压数据的最大值来确定Y轴范围
  let maxVoltage = 0
  for (const v of voltageData) {
    if (v > maxVoltage) maxVoltage = v
  }
  // 避免范围为0, 给一个极小值
  if (maxVoltage < 1e-9) maxVoltage = 1e-9

  const displayMaxVoltage = maxVoltage * 1.2 // 顶部留出20%的余量
  const yScale = plotH / displayMaxVoltage

  // 绘制电压曲线
  ctx.strokeStyle = '#34d399' // 使用一种颜色代表电压
  ctx.beginPath()
  for (let i = 0; i < voltageData.length; i++) {
    const x = margin.left + (i / (voltageData.length - 1)) * plotW
    // Y轴原点在左上角，所以需要用 plotH 减去计算值
    const y = margin.top + plotH - voltageData[i] * yScale
    if (i === 0) {
      ctx.moveTo(x, y)
    } else {
      ctx.lineTo(x, y)
    }
  }
  ctx.stroke()

  // 绘制坐标轴框架
  ctx.strokeStyle = '#CCCCCC'
  ctx.strokeRect(margin.left, margin.top, plotW, plotH)

  // 绘制纵轴刻度和标签 (电压)
  ctx.fillStyle = '#FFFFFF'
  ctx.font = '10px Arial'
  ctx.textAlign = 'right'

  const ySteps = 5 // 分成5个刻度
  for (let i = 0; i <= ySteps; i++) {
    const yValue = (displayMaxVoltage / ySteps) * i
    const yPos = margin.top + plotH - (yValue / displayMaxVoltage) * plotH

    ctx.strokeStyle = '#333333'
    ctx.beginPath()
    ctx.moveTo(margin.left - 5, yPos)
    ctx.lineTo(margin.left, yPos)
    ctx.stroke()

    // 对极小值使用科学计数法
    const displayValue = yValue < 0.001 && yValue > 0 ? yValue.toExponential(1) : yValue.toFixed(3)
    ctx.fillText(displayValue, margin.left - 8, yPos + 3)
  }

  // 绘制横轴时间标签
  const chunkDurationMs = (FFT_SIZE / sampleRate) * 1000
  ctx.textAlign = 'center'
  ctx.fillText('0 ms', margin.left, h - margin.bottom + 15)
  ctx.fillText(
    `${(chunkDurationMs / 2).toFixed(1)} ms`,
    margin.left + plotW / 2,
    h - margin.bottom + 15
  )
  ctx.fillText(
    `${chunkDurationMs.toFixed(2)} ms`,
    margin.left + plotW,
    h - margin.bottom + 15
  )

  // 绘制Y轴单位标签
  ctx.fillStyle = '#FFFFFF'
  ctx.font = '12px Arial'
  ctx.textAlign = 'center'
  ctx.save()
  ctx.translate(margin.left - 45, margin.top + plotH / 2)
  ctx.rotate(-Math.PI / 2)
  ctx.fillText('电压 (mV)', 0, 0)
  ctx.restore()
}

/** 绘制实时频谱图 (修复纵轴刻度和曲线超出问题) */
const drawSpectrum = (fft: number[]) => {
  const canvas = spectrumCanvasRef.value
  const ctx = spCtx
  if (!canvas || !ctx || !iqSampleInfo.value) return

  const { sampleRate, centerFrequency, referenceLevel, bandwidth } = iqSampleInfo.value
  if (!sampleRate || !centerFrequency || referenceLevel === undefined || !bandwidth) {
    console.warn('频谱图绘制失败: 关键参数缺失。', iqSampleInfo.value)
    clearCanvas(ctx, canvas, '频谱图 (错误: 参数缺失)')
    return
  }

  const margin = 50 // 为刻度留出边距
  const w = canvas.width, h = canvas.height
  const plotW = w - margin * 2
  const plotH = h - margin * 2
  
  ctx.fillStyle = '#000000'
  ctx.fillRect(0, 0, w, h)

  // 绘制带宽指示区域
  const centerFreqMHz = centerFrequency / 1e6
  const sampleRateMHz = sampleRate / 1e6
  const bandwidthMHz = bandwidth / 1e6
  const startFreqMHz = centerFreqMHz - sampleRateMHz / 2
  const bwStartX = margin + ((centerFreqMHz - bandwidthMHz / 2 - startFreqMHz) / sampleRateMHz) * plotW
  const bwEndX = margin + ((centerFreqMHz + bandwidthMHz / 2 - startFreqMHz) / sampleRateMHz) * plotW
  ctx.fillStyle = 'rgba(255, 255, 255, 0.1)'
  ctx.fillRect(bwStartX, margin, bwEndX - bwStartX, plotH)
  
  // 绘制坐标轴框架
  ctx.strokeStyle = '#CCCCCC'
  ctx.strokeRect(margin, margin, plotW, plotH)
  
  // 绘制频谱线
  ctx.lineWidth = 1
  ctx.strokeStyle = '#FFD700'
  ctx.beginPath()
  
  // 动态计算频谱的范围，避免信号超出
  let minFft = Math.min(...fft)
  let maxFft = Math.max(...fft)
  
  // 添加调试信息
  console.log('频谱图数据范围:', {
    minFft,
    maxFft,
    referenceLevel,
    fftSample: fft.slice(0, 5)
  })
  
  // 使用动态范围，确保所有信号都在可见范围内
  const maxDb = Math.max(referenceLevel, maxFft + 5) // 给最大值留出5dB余量
  const minDb = Math.min(referenceLevel - 120, minFft - 5) // 给最小值留出5dB余量
  const dbRange = maxDb - minDb
  
  console.log('频谱图显示参数:', { maxDb, minDb, dbRange })

  for (let i = 0; i < fft.length; i++) {
    const x = margin + (i / fft.length) * plotW
    let y = (h - margin) - ((fft[i] - minDb) / dbRange) * plotH
    // 严格限制y坐标在绘图区域内
    y = Math.max(margin + 1, Math.min(h - margin - 1, y))
    if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y)
  }
  ctx.stroke()

  // 绘制纵轴刻度和标签 (功率) - 使用动态范围
  ctx.fillStyle = '#FFFFFF'
  ctx.font = '10px Arial'
  ctx.textAlign = 'right'
  
  const ySteps = 6
  for (let i = 0; i <= ySteps; i++) {
    const dbValue = minDb + (i / ySteps) * dbRange
    const yPos = (h - margin) - (i / ySteps) * plotH
    
    // 绘制刻度线
    ctx.strokeStyle = '#333333'
    ctx.beginPath()
    ctx.moveTo(margin - 5, yPos)
    ctx.lineTo(margin, yPos)
    ctx.stroke()
    
    // 绘制标签 - 显示清楚的单位
    ctx.fillStyle = '#FFFFFF'
    ctx.fillText(`${dbValue.toFixed(0)} dBm`, margin - 8, yPos + 3)
  }

  // 绘制横轴频率标签
  ctx.textAlign = 'center'
  const endFreqMHz = startFreqMHz + sampleRateMHz
  
  // 左侧频率
  ctx.fillText(`${startFreqMHz.toFixed(1)}`, margin, h - 5)
  // 中心频率
  ctx.fillText(`${centerFreqMHz.toFixed(1)}`, w / 2, h - 5)
  // 右侧频率
  ctx.fillText(`${endFreqMHz.toFixed(1)}`, w - margin, h - 5)
  
  // 绘制单位标签
  ctx.fillStyle = '#FFFFFF'
  ctx.font = '12px Arial'
  ctx.textAlign = 'center'
  ctx.fillText('频率 (MHz)', w / 2, h - 20)
  
  // 纵轴单位标签 - 调整位置避免与刻度标签重叠
  ctx.save()
  ctx.translate(60, h / 2)
  ctx.rotate(-Math.PI / 2)
  ctx.fillText('幅度', 0, 0)
  ctx.restore()
  
  // 绘制带宽标识
  ctx.fillStyle = '#FFFFFF'
  ctx.font = '10px Arial'
  ctx.textAlign = 'center'
  const bwCenterX = (bwStartX + bwEndX) / 2
  ctx.fillText(`BW: ${bandwidthMHz.toFixed(1)} MHz`, bwCenterX, margin - 10)
}

/** 绘制历史瀑布图 (修复频率显示问题，使用动态范围) */
const drawWaterfall = () => {
  const canvas = waterfallCanvasRef.value
  const ctx = wfCtx
  if (!canvas || !ctx || !iqSampleInfo.value) return

  const { referenceLevel } = iqSampleInfo.value
  if (referenceLevel === undefined) {
    console.warn('瀑布图绘制失败: referenceLevel 缺失。')
    return
  }

  const margin = 40 // 为频率标签留出边距
  const w = canvas.width, h = canvas.height
  ctx.fillStyle = '#000000'
  ctx.fillRect(0, 0, w, h)

  // 计算所有历史数据的动态范围
  let globalMin = Infinity, globalMax = -Infinity
  for (const fftData of waterfallHistory) {
    const dataMin = Math.min(...fftData)
    const dataMax = Math.max(...fftData)
    globalMin = Math.min(globalMin, dataMin)
    globalMax = Math.max(globalMax, dataMax)
  }
  
  // 使用动态范围
  const maxDb = Math.max(referenceLevel, globalMax + 5)
  const minDb = Math.min(referenceLevel - 120, globalMin - 5)

  // 绘制色带区域（右侧预留空间）
  const colorBarWidth = 20
  const colorBarMargin = 10
  const waterfallWidth = w - colorBarWidth - colorBarMargin - margin
  
  const rectWidth = waterfallWidth / FFT_SIZE
  const lineHeight = 1

  // 绘制瀑布图数据
  for (let lineIndex = 0; lineIndex < waterfallHistory.length; lineIndex++) {
    const fftData = waterfallHistory[lineIndex]
    const yOffset = h - margin - (waterfallHistory.length - lineIndex) * lineHeight
    if (yOffset < margin) continue

    for (let i = 0; i < fftData.length; i++) {
      ctx.fillStyle = mapDbToSpikeColor(fftData[i], minDb, maxDb)
      ctx.fillRect(margin + i * rectWidth, yOffset, Math.ceil(rectWidth), lineHeight)
    }
  }

  // 绘制色带
  drawColorBar(ctx, waterfallWidth + margin + colorBarMargin, 30, colorBarWidth, h - 60, minDb, maxDb)
  
  // 绘制瀑布图的坐标轴标签 (与频谱图对齐)
  const { sampleRate, centerFrequency } = iqSampleInfo.value
  if(sampleRate && centerFrequency) {
    const centerFreqMHz = centerFrequency / 1e6
    const sampleRateMHz = sampleRate / 1e6
    const startFreqMHz = centerFreqMHz - sampleRateMHz / 2
    const endFreqMHz = startFreqMHz + sampleRateMHz
    
    ctx.fillStyle = '#FFFFFF'
    ctx.font = '11px Arial'
    
    // 确保频率标签在可见区域
    ctx.textAlign = 'left'
    ctx.fillText(`${startFreqMHz.toFixed(1)} MHz`, margin + 5, h - 5)
    
    ctx.textAlign = 'center'
    ctx.fillText(`${centerFreqMHz.toFixed(1)} MHz`, margin + waterfallWidth / 2, h - 5)
    
    ctx.textAlign = 'right'
    ctx.fillText(`${endFreqMHz.toFixed(1)} MHz`, margin + waterfallWidth - 5, h - 5)
    
    // 绘制频率轴标签
    ctx.textAlign = 'center'
    ctx.font = '12px Arial'
    ctx.fillText('频率 (MHz)', margin + waterfallWidth / 2, h - 20)
  }
}

/** 绘制色带 */
const drawColorBar = (ctx: CanvasRenderingContext2D, x: number, y: number, width: number, height: number, minDb: number, maxDb: number) => {
  const steps = 100
  const stepHeight = height / steps
  
  // 绘制色带渐变
  for (let i = 0; i < steps; i++) {
    const value = i / (steps - 1)
    const dbValue = minDb + value * (maxDb - minDb)
    ctx.fillStyle = mapDbToSpikeColor(dbValue, minDb, maxDb)
    ctx.fillRect(x, y + height - (i + 1) * stepHeight, width, Math.ceil(stepHeight))
  }
  
  // 绘制色带边框
  ctx.strokeStyle = '#FFFFFF'
  ctx.lineWidth = 1
  ctx.strokeRect(x, y, width, height)
  
  // 绘制刻度标签
  ctx.fillStyle = '#FFFFFF'
  ctx.font = '10px Arial'
  ctx.textAlign = 'left'
  
  const labelSteps = 5
  for (let i = 0; i <= labelSteps; i++) {
    const value = i / labelSteps
    const dbValue = minDb + value * (maxDb - minDb)
    const labelY = y + height - value * height
    
    // 绘制刻度线
    ctx.beginPath()
    ctx.moveTo(x, labelY)
    ctx.lineTo(x + width, labelY)
    ctx.strokeStyle = '#666666'
    ctx.stroke()
    
    // 绘制标签
    ctx.fillText(`${dbValue.toFixed(0)}`, x + width + 3, labelY + 3)
  }
  
  // 绘制单位标签
  ctx.textAlign = 'center'
  ctx.font = '11px Arial'
  ctx.save()
  ctx.translate(x + width / 2, y - 10)
  ctx.fillText('dBm', 0, 0)
  ctx.restore()
}

/** 将dB值映射到颜色 (逻辑保持不变) */
const mapDbToSpikeColor = (db: number, minDb: number, maxDb: number): string => {
  let value = (db - minDb) / (maxDb - minDb)
  value = Math.max(0.0, Math.min(1.0, value))
  const hue = 240 - value * 240
  return `hsl(${hue}, 100%, 50%)`
}
</script>

<style scoped>
.control-panel {
  display: flex;
  align-items: center;
  gap: 20px;
  margin-bottom: 5px;
  padding: 0 10px;
}
.speed-control, .waterfall-depth-control {
  display: flex;
  align-items: center;
  gap: 10px;
}
.status-label {
  flex-grow: 1;
  text-align: right;
  color: #909399;
}
.progress-bar-container {
  padding: 0 10px 15px;
}
.chart-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  grid-template-rows: 1fr 1fr;
  gap: 15px;
  height: 68vh;
}
.chart-container:nth-child(1),
.chart-container:nth-child(2) {
  height: auto;
}
.waterfall-full-width {
  grid-column: span 2;
  height: auto;
}
.chart-container {
  display: flex;
  flex-direction: column;
  border: 1px solid #dcdfe6;
  border-radius: 4px;
  background-color: #000;
  overflow: hidden;
}
.chart-title {
  padding: 5px;
  text-align: center;
  background-color: #f5f7fa;
  color: #303133;
  font-size: 14px;
}
.chart-container canvas {
  flex-grow: 1;
  width: 100%;
  height: 100%;
}
</style>
