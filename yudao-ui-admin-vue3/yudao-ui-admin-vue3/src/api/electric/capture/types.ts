// ================== 采集任务相关类型定义 ==================

/**
 * 【请求】发起采集任务的参数 VO
 * 对应后端: CaptureTaskCreateReqVO.java
 */
export interface CaptureTaskCreateReqVO {
  center_freq: number
  sample_rate: number
  bandwidth: number
  duration_s: number
  reference_level: number
  filename: string
  medium: string
  signal_type: string
  signal_special_type?: string  // 新增信号特殊类型字段
}

/**
 * 【响应】采集启动后，后端返回的任务信息
 * 对应后端: PythonTaskResponse DTO
 */
export interface CaptureTaskInfo {
  task_id: string
  status: string
  message: string
}

/**
 * 【响应】查询任务状态时，后端返回的状态信息
 * 对应后端: PythonStatusResponse DTO
 */
export interface CaptureStatusInfo {
  task_id: string
  status: 'running' | 'completed' | 'failed' | 'stopped'
  progress: number
  message: string
  files?: FileMetadata[]
  sample_rate?: number
  scale_factor?: number
}

/**
 * 文件元数据
 */
export interface FileMetadata {
  file_path: string
  file_size: number
  sample_count: number
}

// ================== API 函数 ==================

import request from '@/config/axios'

/**
 * 【采集控制】启动一个新的采集任务 - 使用完整参数
 * @param data 采集参数
 * @returns 返回一个包含任务ID的对象
 */
export const startCaptureTask = (data: CaptureTaskCreateReqVO) => {
  return request.post<CaptureTaskInfo>({ url: '/electric/capture/start', data })
}
