// 文件路径: src/api/denoising/rigolCapture.ts
import request from '@/config/axios'

// 连接示波器的请求参数类型
export interface RigolConnectReq {
  ip: string
}

// 采集波形的请求参数类型
export interface RigolCaptureReq {
  channel: number[]
  sample_depth: string
  sample_rate: number
  filename: string
  // 【关键修改】以下为附加信息，字段改为 snake_case 以匹配后端
  signal_type: string
  medium: string
  signal_param_value: string
}

// Python服务返回的启动任务响应
export interface RigolTaskInfo {
  status: string
  message: string
  task_id: string
}

// Python服务返回的任务状态响应
export interface RigolCaptureStatusInfo {
  status: 'running' | 'completed' | 'failed' | 'stopped' | 'accepted'
  message: string
  result: {
    file_path: string
    channels_captured: string[]
    original_request: RigolCaptureReq // 此处引用的接口也已更新
  } | null
}

// 连接到 Rigol 示波器
export const connectRigol = (data: RigolConnectReq) => {
  return request.post({ url: '/denoising/rigol-capture/connect', data })
}

// 启动 Rigol 异步采集任务
export const startRigolCapture = (data: RigolCaptureReq): Promise<RigolTaskInfo> => {
  return request.post({
    url: '/denoising/rigol-capture/capture/start',
    data
  })
}

// 获取 Rigol 采集任务的状态
export const getRigolCaptureStatus = (taskId: string): Promise<RigolCaptureStatusInfo> => {
  return request.get({ url: `/denoising/rigol-capture/capture/status/${taskId}` })
}

// [新增] 停止 Rigol 采集任务 (与后端python服务对齐)
export const stopRigolCapture = (taskId: string): Promise<any> => {
  return request.post({ url: `/denoising/rigol-capture/capture/stop/${taskId}` })
}

// 断开与 Rigol 示波器的连接
export const disconnectRigol = () => {
  return request.post({ url: '/denoising/rigol-capture/disconnect' })
}
