import request from '@/config/axios'
// 在 IqSampleApi 之前定义一个用于 L2 分析的请求体接口
export interface Layer2BatchRequest {
  ids: number[];
  signalSpecialType?: string; // 添加特殊字段
}

// ================== 通用 IQ 样本定义 ==================
export interface IqSampleVO {
  id: number
  fileSize: number
  path: string
  fileName: string
  signalType: string
  signalSpecialType?: string // 新增字段
  status: number
  medium: string
  sampleRate: number
  centerFrequency: number
  bandwidth: number
  signalInject: string
  referenceLevel: number
  scaleFactor: number
  decimation: number
  samplesPerCapture: number
  createTime?: string
}
// ================== 可视化功能所需定义 ==================
export interface IqDataVO {
  idata: number[]
  qdata: number[]
  fftMagnitudeDb: number[]
  nextOffset: number
  isEndOfFile: boolean
}

// ================== 智能分析功能所需定义 ==================
export interface Layer1ResultItem {
  id: number
  fileName: string
  cableType: string
  confidence: number
  medium?: string
}

export interface TwoLayerClassificationResultVO {
  layer1Results: Layer1ResultItem[]
}

export interface Layer2ResultVO {
  svgUrl?: string
  svgContent?: string // Base64编码的SVG内容，对应Java后端的svg_content字段
  message?: string
}
// ================== API 函数集合 ==================
export const IqSampleApi = {
  getIqSamplePage: async (params: any) => {
    return await request.get({ url: `/electric/iq-sample/page`, params })
  },
  getIqSample: async (id: number) => {
    return await request.get({ url: `/electric/iq-sample/get?id=` + id })
  },
  createIqSample: async (data: IqSampleVO) => {
    return await request.post({ url: `/electric/iq-sample/create`, data })
  },
  updateIqSample: async (data: IqSampleVO) => {
    return await request.put({ url: `/electric/iq-sample/update`, data })
  },
  deleteIqSample: async (id: number) => {
    return await request.delete({ url: `/electric/iq-sample/delete?id=` + id })
  },
  exportIqSample: async (params: any) => {
    return await request.download({ url: `/electric/iq-sample/export-excel`, params })
  },
  getIqData: async (params: { id: number; offset: number }): Promise<IqDataVO> => {
    return await request.get({ url: `/electric/iq-sample/data`, params })
  },
  classifyLayer1: async (ids: number[]): Promise<TwoLayerClassificationResultVO> => {
    // 【重要修改】: 在这里为第一层分析接口单独设置更长的超时时间
    return await request.post({
      url: `/electric/classification/classify-layer1`,
      data: ids,
      timeout: 300000 // 设置超时时间为 5 分钟 (300,000 毫秒)
    })
  },

  // --- 【核心修正】: 所有第二层分类接口都统一使用 Layer2BatchRequest 作为参数 ---

  /**
   * 串行线波特率分析
   * @param data 包含 ids 和 signalSpecialType 的请求对象
   */
  classifyBaudRateBatch: async (data: Layer2BatchRequest): Promise<Layer2ResultVO> => {
    if (!data.ids || data.ids.length === 0) throw new Error('请至少选择一个串行线样本进行处理');
    return await request.post({ url: `/electric/classification/classify-baud-rate`, data: data });
  },

  /**
   * 网线协议分析
   * @param data 包含 ids 和 signalSpecialType 的请求对象
   */
  classifyNetworkProtocolBatch: async (data: Layer2BatchRequest): Promise<Layer2ResultVO> => {
    if (!data.ids || data.ids.length === 0) throw new Error('请至少选择一个网线样本进行处理');
    return await request.post({ url: `/electric/classification/classify-network-protocol`, data: data });
  },

  /**
   * VGA信号分析
   * @param data 包含 ids 和 signalSpecialType 的请求对象
   */
  classifyVgaBatch: async (data: Layer2BatchRequest): Promise<Layer2ResultVO> => {
    if (!data.ids || data.ids.length === 0) throw new Error('请至少选择一个VGA样本进行处理');
    return await request.post({ url: `/electric/classification/classify-vga`, data: data });
  },

  /**
   * 被复线分析
   * @param data 包含 ids 和 signalSpecialType 的请求对象
   */
  classifyTwistedPairBatch: async (data: Layer2BatchRequest): Promise<Layer2ResultVO> => {
    if (!data.ids || data.ids.length === 0) throw new Error('请至少选择一个被复线样本进行处理');
    return await request.post({ url: `/electric/classification/classify-twisted-pair`, data: data });
  }
}

