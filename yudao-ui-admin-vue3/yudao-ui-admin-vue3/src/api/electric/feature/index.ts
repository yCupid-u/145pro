import request from '@/config/axios'

// 可复用的响应数据类型接口
export interface FeatureResult {
  message: string;
  features: Record<string, number[]>;
}

/**
 * 计算全部13个特征 API
 * @param sampleId 样本的ID
 */
export const calculateAllFeatures = (sampleId: number): Promise<FeatureResult> => {
  return request.get({
    url: '/feature/analysis/calculate',
    params: { sampleId }
  })
}

/**
 * 计算关键3个特征 API
 * @param sampleId 样本的ID
 */
export const calculateKeyFeatures = (sampleId: number): Promise<FeatureResult> => {
  return request.get({
    url: '/feature/analysis/calculate-key',
    params: { sampleId }
  })
}
