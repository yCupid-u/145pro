// 文件路径: src/api/denoising/csvCapture.ts
import request from '@/config/axios'

// 定义后端 CsvCaptureTaskCreateReqVO 对应的接口
export interface CsvCaptureTaskCreateReqVO {
  file_name: string
  signal_type?: string
  medium?: string
  sample_rate: number
  storage_depth: number
  storage_channel?: string
  signal_param_value?: string
}

// 定义后端 PythonTaskResponse 对应的接口
export interface CaptureTaskInfo {
  status: string
  message: string
  task_id: string
}

// 定义后端 PythonStatusResponse 对应的接口
export interface CaptureStatusInfo {
  task_id: string
  status: 'running' | 'completed' | 'failed' | 'stopped' | 'accepted'
  progress: number
  message: string
  files: any[] // 根据需要可以定义更详细的文件类型
}

// 启动CSV采集
export const startCsvCapture = (data: CsvCaptureTaskCreateReqVO): Promise<CaptureTaskInfo> => {
  return request.post({ url: '/denoising/csv-capture/start', data })
}

// 获取CSV采集状态
export const getCsvCaptureStatus = (taskId: string): Promise<CaptureStatusInfo> => {
  return request.get({ url: `/denoising/csv-capture/status/${taskId}` })
}

// 停止CSV采集
export const stopCsvCapture = (taskId: string): Promise<any> => {
  return request.post({ url: `/denoising/csv-capture/stop/${taskId}` })
}

// ========== 文件 2: 新增API - csvRecords.ts ==========
// 文件路径: src/api/denoising/csvRecords.ts
import request from '@/config/axios'

// 定义denoising_csv_records表对应的VO
export interface CsvRecordVO {
  id: number
  fileName: string
  csvFilePath: string
  signalType: string
  medium: string
  sampleRate: number
  sampleLength: number
  signalParamValue: string
  processedAt: string
  createTime: string
}

// 获取CSV记录分页
export const getCsvRecordsPage = (params) => {
  return request.get({ url: '/denoising/csv-records/page', params })
}

// 删除CSV记录
export const deleteCsvRecord = (id: number) => {
  return request.delete({ url: '/denoising/csv-records/delete?id=' + id })
}
