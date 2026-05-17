import request from '@/config/axios'
import type { PageResult } from '@/api/common'

// ================== 类型定义 ==================

/**
 * 【请求】发起采集任务的参数 VO
 */
export interface CaptureStartReqVO {
  center_freq: number
  decimation: number
  bandwidth: number
  samples_per_capture: number
  reference_level: number
  filename: string
  signal_type: string
  signal_special_type?: string  // 新增字段
  
}

/**
 * 【响应】采集启动后，后端返回的任务信息
 * 注意：根据后端 DTO，字段为 task_id
 */
export interface CaptureTaskInfo {
  task_id: string // 修复：匹配后端 JSON 字段名
  status: string
  message: string
}

/**
 * 【响应】查询任务状态时，后端返回的状态信息
 */
export interface CaptureStatusInfo {
  task_id: string // 修复：匹配后端 JSON 字段名
  status: 'running' | 'completed' | 'failed' | 'stopped'
  progress: number
  message: string
}

// ================== API 函数 ==================

/**
 * 【设备管理】请求连接设备
 */
export const connectDevice = () => {
  return request.post({ url: '/electric/capture/device/connect' })
}

/**
 * 【设备管理】请求断开设备
 */
export const disconnectDevice = () => {
  return request.post({ url: '/electric/capture/device/disconnect' })
}

/**
 * 【采集控制】启动一个新的采集任务
 * @param data 采集参数
 * @returns 返回一个包含任务ID的对象
 */
export const startCapture = (data: CaptureStartReqVO) => {
  return request.post<CaptureTaskInfo>({ url: '/electric/capture/start', data })
}

/**
 * 【采集控制】查询指定任务的状态
 * @param taskId 任务ID
 */
export const getCaptureStatus = (taskId: string) => {
  return request.get<CaptureStatusInfo>({ url: `/electric/capture/status/${taskId}` })
}

/**
 * 【采集控制】请求停止一个正在运行的采集任务
 * @param taskId 任务ID
 */
export const stopCapture = (taskId: string) => {
  return request.post({ url: `/electric/capture/stop/${taskId}` })
}

// 注意：获取历史记录的功能已转移到 iqSample 的 API 中，此处的 getCaptureHistoryPage 不再需要。
