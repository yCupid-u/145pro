/**
 * 大型IQ数据处理配置
 * 针对2GB+文件的性能优化配置
 */

export const LARGE_IQ_CONFIG = {
  // 文件处理配置
  FILE_PROCESSING: {
    // 分片大小（64MB - 适合网络传输和内存使用的平衡）
    CHUNK_SIZE: 64 * 1024 * 1024,
    
    // 最大并发上传数（根据网络带宽调整）
    MAX_CONCURRENT_UPLOADS: 4,
    
    // 最大重试次数
    MAX_RETRIES: 3,
    
    // 上传超时时间（5分钟）
    UPLOAD_TIMEOUT: 5 * 60 * 1000,
    
    // 支持的文件格式
    SUPPORTED_FORMATS: [
      'bin', 'dat', 'iq', 'raw', 'cf32', 'cs16'
    ]
  },

  // 内存管理配置
  MEMORY_MANAGEMENT: {
    // 内存映射文件阈值（超过此大小使用内存映射）
    MMAP_THRESHOLD: 500 * 1024 * 1024, // 500MB
    
    // 缓冲区大小
    BUFFER_SIZE: 16 * 1024 * 1024, // 16MB
    
    // 最大内存使用量（系统内存的25%）
    MAX_MEMORY_USAGE: 0.25,
    
    // 垃圾回收阈值
    GC_THRESHOLD: 0.8
  },

  // 数据压缩配置
  COMPRESSION: {
    // 压缩算法优先级
    ALGORITHMS: ['zstd', 'lz4', 'gzip'],
    
    // 压缩级别（速度优先）
    LEVEL: 3,
    
    // 压缩阈值（超过此大小才压缩）
    THRESHOLD: 100 * 1024 * 1024, // 100MB
    
    // 压缩比预期
    EXPECTED_RATIO: 0.6
  },

  // 网络传输配置
  NETWORK: {
    // WebSocket缓冲区大小
    WS_BUFFER_SIZE: 2 * 1024 * 1024, // 2MB
    
    // TCP接收缓冲区大小
    TCP_RECV_BUFFER: 4 * 1024 * 1024, // 4MB
    
    // 网络超时配置
    TIMEOUTS: {
      connect: 10000,    // 10秒
      receive: 30000,    // 30秒
      send: 60000        // 60秒
    },
    
    // 最大带宽使用率
    MAX_BANDWIDTH_USAGE: 0.8
  },

  // 存储配置
  STORAGE: {
    // 临时文件目录
    TEMP_DIR: '/tmp/iq_processing',
    
    // 分片存储目录
    CHUNK_DIR: '/data/iq_chunks',
    
    // 最终文件存储目录
    FINAL_DIR: '/data/iq_files',
    
    // 存储策略
    STRATEGY: 'tiered', // 'local', 'distributed', 'tiered'
    
    // 清理策略
    CLEANUP: {
      temp_file_ttl: 24 * 60 * 60, // 24小时
      chunk_ttl: 7 * 24 * 60 * 60,  // 7天
      auto_cleanup: true
    }
  },

  // 性能监控配置
  PERFORMANCE: {
    // 监控间隔（毫秒）
    MONITOR_INTERVAL: 1000,
    
    // 性能指标阈值
    THRESHOLDS: {
      cpu_usage: 80,           // CPU使用率 %
      memory_usage: 75,        // 内存使用率 %
      disk_io_wait: 20,        // 磁盘IO等待 %
      network_latency: 100     // 网络延迟 ms
    },
    
    // 自动优化
    AUTO_OPTIMIZATION: true
  },

  // 数据处理流水线配置
  PIPELINE: {
    // 流水线阶段
    STAGES: [
      'upload',      // 上传
      'validate',    // 验证
      'decompress',  // 解压
      'preprocess',  // 预处理
      'analyze',     // 分析
      'store'        // 存储
    ],
    
    // 每个阶段的并行度
    PARALLELISM: {
      upload: 4,
      validate: 2,
      decompress: 2,
      preprocess: 8,
      analyze: 16,
      store: 4
    },
    
    // 队列大小
    QUEUE_SIZE: 100
  },

  // 硬件优化配置
  HARDWARE: {
    // SIMD指令集使用
    SIMD_ENABLED: true,
    
    // GPU加速（如果可用）
    GPU_ACCELERATION: false,
    
    // 多线程配置
    THREAD_POOL_SIZE: navigator.hardwareConcurrency || 4,
    
    // 优先使用的存储类型
    PREFERRED_STORAGE: 'nvme' // 'nvme', 'ssd', 'hdd'
  }
}

/**
 * 根据系统性能动态调整配置
 */
export function optimizeConfigForSystem() {
  const config = { ...LARGE_IQ_CONFIG }
  
  // 检测系统内存
  if (navigator.deviceMemory) {
    const memoryGB = navigator.deviceMemory
    
    if (memoryGB >= 16) {
      // 大内存系统优化
      config.MEMORY_MANAGEMENT.BUFFER_SIZE = 32 * 1024 * 1024 // 32MB
      config.FILE_PROCESSING.MAX_CONCURRENT_UPLOADS = 8
      config.PIPELINE.PARALLELISM.preprocess = 16
    } else if (memoryGB <= 4) {
      // 小内存系统优化
      config.MEMORY_MANAGEMENT.BUFFER_SIZE = 8 * 1024 * 1024 // 8MB
      config.FILE_PROCESSING.MAX_CONCURRENT_UPLOADS = 2
      config.PIPELINE.PARALLELISM.preprocess = 4
    }
  }
  
  // 检测网络连接
  if (navigator.connection) {
    const connection = navigator.connection
    const effectiveType = connection.effectiveType
    
    if (effectiveType === '4g' || effectiveType === '5g') {
      // 高速网络优化
      config.FILE_PROCESSING.CHUNK_SIZE = 128 * 1024 * 1024 // 128MB
      config.NETWORK.MAX_BANDWIDTH_USAGE = 0.9
    } else if (effectiveType === '3g' || effectiveType === 'slow-2g') {
      // 慢速网络优化
      config.FILE_PROCESSING.CHUNK_SIZE = 16 * 1024 * 1024 // 16MB
      config.FILE_PROCESSING.MAX_CONCURRENT_UPLOADS = 2
      config.NETWORK.MAX_BANDWIDTH_USAGE = 0.6
    }
  }
  
  return config
}

/**
 * 性能预估工具
 */
export class PerformanceEstimator {
  /**
   * 估算2GB文件的处理时间
   * @param {number} fileSizeBytes 文件大小（字节）
   * @param {string} networkType 网络类型
   * @param {string} storageType 存储类型
   */
  static estimateProcessingTime(fileSizeBytes = 2 * 1024 * 1024 * 1024, networkType = '4g', storageType = 'nvme') {
    const fileSizeGB = fileSizeBytes / (1024 * 1024 * 1024)
    
    // 网络速度（MB/s）
    const networkSpeeds = {
      '5g': 100,
      '4g': 25,
      '3g': 1.5,
      'wifi': 50,
      'ethernet': 125
    }
    
    // 存储速度（MB/s）
    const storageSpeeds = {
      'nvme': 3500,
      'ssd': 550,
      'hdd': 120
    }
    
    const networkSpeed = networkSpeeds[networkType] || 25
    const storageSpeed = storageSpeeds[storageType] || 550
    
    // 各阶段耗时估算（秒）
    const uploadTime = (fileSizeBytes / (1024 * 1024)) / networkSpeed
    const storeTime = (fileSizeBytes / (1024 * 1024)) / storageSpeed
    const processTime = fileSizeGB * 30 // 每GB约30秒处理时间
    
    return {
      upload: Math.ceil(uploadTime),
      storage: Math.ceil(storeTime),
      processing: Math.ceil(processTime),
      total: Math.ceil(uploadTime + storeTime + processTime),
      breakdown: {
        upload: `${Math.ceil(uploadTime)}秒 (${Math.round(uploadTime/60*10)/10}分钟)`,
        storage: `${Math.ceil(storeTime)}秒`,
        processing: `${Math.ceil(processTime)}秒 (${Math.round(processTime/60*10)/10}分钟)`,
        total: `${Math.ceil(uploadTime + storeTime + processTime)}秒 (${Math.round((uploadTime + storeTime + processTime)/60*10)/10}分钟)`
      }
    }
  }
}

export default LARGE_IQ_CONFIG
