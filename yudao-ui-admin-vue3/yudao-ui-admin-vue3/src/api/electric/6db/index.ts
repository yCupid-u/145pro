import request from '@/config/axios' // Assuming this is your configured axios instance
import type { PageResult } from '@/api/common' // Assuming this path is correct in your project

// =================================================================
// ==================== TYPE DEFINITIONS ===========================
// =================================================================

/**
 * 【请求】发起采集任务的参数 VO
 * Corresponds to: CaptureTaskCreateReqVO.java
 */
export interface CaptureStartReqVO {
  center_freq: number;
  decimation: number;
  bandwidth: number;
  samples_per_capture: number;
  reference_level: number;
  filename: string;
  signal_type: string;
  signal_special_type?: string;  // 新增字段
}

/**
 * 【响应】采集启动后，后端返回的任务信息
 * Corresponds to: PythonTaskResponse DTO in CaptureController.java
 */
export interface CaptureTaskResponse {
  status: string;
  message: string;
  task_id: string;
}

/**
 * 【响应】查询任务状态时，后端返回的状态信息
 * Corresponds to: PythonStatusResponse DTO in CaptureController.java
 */
export interface CaptureStatusResponse {
  task_id: string;
  status: 'running' | 'completed' | 'failed' | 'stopped';
  progress: number;
  message: string;
  file_path?: string;
  file_size?: number;
  sample_rate?: number;
}

/**
 * 【响应】IQ样本元数据
 * Corresponds to: IqSampleRespVO.java
 */
export interface IqSampleRespVO {
    id: number;
    path: string;
    fileName: string;
    status: number;
    samplesPerCapture: number;
    medium: string;
    sampleRate: number; // in Hz
    centerFrequency: number; // in Hz
    bandwidth: number; // in Hz
    referenceLevel: number;
    createTime: string;
}

/**
 * 【请求】IQ样本分页查询参数
 * Corresponds to: IqSamplePageReqVO.java
 */
export interface IqSamplePageReqVO {
    pageNo?: number;
    pageSize?: number;
    fileName?: string;
    medium?: string;
    signalType?: string;
    signalSpecialType?: string;
    signalInject?: string;
    createTime?: string | string[];
}

/**
 * 【响应】IQ可视化数据
 * Corresponds to: IqDataVO.java
 */
export interface IqDataVO {
  idata: number[];
  qdata: number[];
  fftMagnitudeDb: number[];
  nextOffset: number;
  isEndOfFile: boolean;
}


// =================================================================
// ==================== API FUNCTIONS ==============================
// =================================================================

// --- APIs from CaptureController.java ---
const CAPTURE_BASE_URL = '/electric/capture';

export const connectDevice = () => {
  return request.post({ url: `${CAPTURE_BASE_URL}/device/connect` });
};

export const disconnectDevice = () => {
  return request.post({ url: `${CAPTURE_BASE_URL}/device/disconnect` });
};

export const startCapture = (data: CaptureStartReqVO) => {
  return request.post<CaptureTaskResponse>({ url: `${CAPTURE_BASE_URL}/start`, data });
};

export const getCaptureStatus = (taskId: string) => {
  return request.get<CaptureStatusResponse>({ url: `${CAPTURE_BASE_URL}/status/${taskId}` });
};


// --- APIs from IqSampleController.java ---
const IQ_SAMPLE_BASE_URL = '/electric/iq-sample';

export const getIqSamplePage = (params: IqSamplePageReqVO) => {
  return request.get<PageResult<IqSampleRespVO>>({ url: `${IQ_SAMPLE_BASE_URL}/page`, params });
};

/**
 * 【API】获取单个IQ样本元数据
 * @param id 样本ID
 */
export const getIqSample = (id: number) => {
  return request.get<IqSampleRespVO>({ url: `${IQ_SAMPLE_BASE_URL}/get`, params: { id } });
}


// --- APIs from IqDataController.java ---
const IQ_DATA_BASE_URL = '/electric/iq-data';

export const getIqDataForVisualization = (id: number) => {
  // The backend controller expects `id` and `offset` as @RequestParam
  // We start with offset 0 since we want the whole signal's FFT at once for this use case.
  const params = { id, offset: 0 }; 
  return request.get<IqDataVO>({ url: `${IQ_DATA_BASE_URL}/visualize`, params });
};
