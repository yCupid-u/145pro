// 文件路径: src/api/denoising/hotlines/hotlines.ts
// 说明: 这是热线分析功能唯一的、权威的 API 定义文件。

import request from '@/config/axios'
import type {
  GradCAMAnalyzeReqVO,
  GradCAMAnalyzeRespVO,
  FeatureExtractionReqVO,
  FeatureExtractionRespVO
} from './types' // 从 types.ts 导入类型

// 导出 HotlinesApi 对象，包含所有接口函数
export const HotlinesApi = {
  /**
   * 调用Grad-CAM工具函数生成信号热力图
   * @param data 请求参数，包含 modelType 和 filePath
   */
  analyzeGradCAM: (data: GradCAMAnalyzeReqVO): Promise<GradCAMAnalyzeRespVO> => {
    return request.post({ url: '/denoising/hotlines/grad-cam/analyze', data })
  },

  /**
   * 调用模型对信号进行可解释特征提取（去噪）
   * @param data 请求参数，包含 modelType 和 filePath
   */
  analyzeFeatureExtraction: (data: FeatureExtractionReqVO): Promise<FeatureExtractionRespVO> => {
    return request.post({ url: '/denoising/hotlines/feature-extraction/extract', data })
  }
}
