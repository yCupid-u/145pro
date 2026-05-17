// =================================================================================
// 文件 1: src/api/electric/kg.ts (API 定义文件 - TypeScript)
// 作用: 定义与后端交互的 API 函数
// =================================================================================

import request from '@/config/axios'

// 定义请求体的数据类型
export interface KgRequest {
  source_name: string;
}

// 查询所有泄漏源列表
export const getKgSources = (): Promise<string[]> => {
  return request.get({ url: '/electric/kg/sources' })
}

// 分析指定的泄漏源 (信号分析)
export const fileAnalyzeKgSource = (data: KgRequest): Promise<string> => {
  return request.post({ url: '/electric/kg/file-analyze', data: data })
}

// 分析文本问题 (文本问答)
export const textAnalyzeKgSource = (data: KgRequest): Promise<string> => {
  return request.post({ url: '/electric/kg/text-analyze', data: data })
}
