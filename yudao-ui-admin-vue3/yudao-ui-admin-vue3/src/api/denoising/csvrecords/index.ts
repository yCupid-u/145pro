import request from '@/config/axios'

// CSV文件记录的VO (视图对象) 定义
export interface CsvRecordsVO {
  id: number // 主键ID
  fileName: string // 原始CSV文件名
  csvFilePath: string // CSV文件的完整存储路径
  signalType: string // 信号类型 (例如：数据报文信号)
  medium: string // 传输介质 (例如：被复线)
  sampleRate: number // 采样率 (Hz)
  sampleLength: number // 样本长度 (点数)
  signalParamValue: string // 信号特定参数值
  createTime: Date // 记录创建时间
}

// CSV文件记录管理相关的 API
export const CsvRecordsApi = {
  // 查询CSV文件记录分页
  getCsvRecordsPage: async (params: any) => {
    return await request.get({ url: `/denoising/csv-records/page`, params })
  },

  // 查询单个CSV文件记录详情
  getCsvRecord: async (id: number) => {
    return await request.get({ url: `/denoising/csv-records/get?id=` + id })
  },

  // 新增CSV文件记录
  createCsvRecords: async (data: CsvRecordsVO) => {
    return await request.post({ url: `/denoising/csv-records/create`, data })
  },

  // 修改CSV文件记录
  updateCsvRecords: async (data: CsvRecordsVO) => {
    return await request.put({ url: `/denoising/csv-records/update`, data })
  },

  // 删除CSV文件记录
  deleteCsvRecords: async (id: number) => {
    return await request.delete({ url: `/denoising/csv-records/delete?id=` + id })
  },

  // 导出CSV文件记录 Excel
  exportCsvRecords: async (params: any) => {
    return await request.download({ url: `/denoising/csv-records/export-excel`, params })
  },
}

// 分析功能相关的 API
export const AnalysisApi = {
  /**
   * 执行 Grad-CAM 分析
   * @param params - 参数对象，应包含 filePath
   */
  executeGradCam: async (params: { filePath: string }) => {
    // 【已修复】更新为与后端 Controller 一致的 URL
    return await request.post({ url: `/denoising/hotlines/grad-cam/analyze`, data: params })
  },

  /**
   * 执行特征提取分析
   * @param params - 参数对象，应包含 filePath
   */
  executeFeatureExtraction: async (params: { filePath: string }) => {
    // 【已修复】更新为与后端 Controller 一致的 URL
    return await request.post({ url: `/denoising/hotlines/feature-extraction/extract`, data: params })
  },
}


