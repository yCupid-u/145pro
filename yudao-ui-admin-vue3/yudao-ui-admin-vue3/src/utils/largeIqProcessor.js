/**
 * 大型IQ数据文件处理工具类
 * 针对2GB+文件优化的高性能处理方案
 */

class LargeIqFileProcessor {
  constructor() {
    this.chunkSize = 64 * 1024 * 1024 // 64MB per chunk
    this.maxConcurrentChunks = 4 // 并发上传数
    this.compressionWorker = null
    this.uploadWorkers = []
  }

  /**
   * 分片上传大文件
   * @param {File} file IQ数据文件
   * @param {Function} progressCallback 进度回调
   * @param {Function} speedCallback 速度回调
   */
  async uploadLargeIqFile(file, progressCallback, speedCallback) {
    const startTime = Date.now()
    let uploadedBytes = 0

    try {
      // 1. 初始化上传会话
      const sessionInfo = await this.initUploadSession(file)
      
      // 2. 计算文件分片
      const chunks = this.calculateChunks(file)
      
      // 3. 并发上传分片
      const uploadPromises = []
      const semaphore = new Semaphore(this.maxConcurrentChunks)
      
      for (let i = 0; i < chunks.length; i++) {
        const uploadPromise = semaphore.acquire().then(async (release) => {
          try {
            const chunk = chunks[i]
            const chunkData = await this.readFileChunk(file, chunk.start, chunk.end)
            
            // 上传分片
            await this.uploadChunkWithRetry(sessionInfo.sessionId, {
              chunkIndex: i,
              chunkData: chunkData,
              chunkHash: await this.calculateChunkHash(chunkData)
            })
            
            uploadedBytes += chunk.size
            const progress = (uploadedBytes / file.size) * 100
            const speed = this.calculateUploadSpeed(uploadedBytes, startTime)
            
            progressCallback?.(progress)
            speedCallback?.(speed)
            
          } finally {
            release()
          }
        })
        
        uploadPromises.push(uploadPromise)
      }
      
      // 4. 等待所有分片上传完成
      await Promise.all(uploadPromises)
      
      // 5. 完成上传并开始处理
      const result = await this.completeUpload(sessionInfo.sessionId)
      
      return {
        success: true,
        fileId: result.fileId,
        uploadTime: Date.now() - startTime,
        averageSpeed: this.calculateUploadSpeed(file.size, startTime)
      }
      
    } catch (error) {
      console.error('大文件上传失败:', error)
      throw error
    }
  }

  /**
   * 初始化上传会话
   */
  async initUploadSession(file) {
    const fileHash = await this.calculateFileHash(file)
    
    const sessionInfo = await initLargeFileUploadApi({
      fileName: file.name,
      fileSize: file.size,
      chunkSize: this.chunkSize,
      fileHash: fileHash,
      fileType: 'iq_data'
    })
    
    return sessionInfo
  }

  /**
   * 计算文件分片信息
   */
  calculateChunks(file) {
    const chunks = []
    let start = 0
    
    while (start < file.size) {
      const end = Math.min(start + this.chunkSize, file.size)
      chunks.push({
        start,
        end,
        size: end - start,
        index: chunks.length
      })
      start = end
    }
    
    return chunks
  }

  /**
   * 读取文件分片
   */
  async readFileChunk(file, start, end) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader()
      reader.onload = (e) => resolve(new Uint8Array(e.target.result))
      reader.onerror = reject
      reader.readAsArrayBuffer(file.slice(start, end))
    })
  }

  /**
   * 带重试的分片上传
   */
  async uploadChunkWithRetry(sessionId, chunkInfo, maxRetries = 3) {
    let lastError
    
    for (let attempt = 0; attempt < maxRetries; attempt++) {
      try {
        await uploadIqChunkApi({ sessionId }, chunkInfo)
        return
      } catch (error) {
        lastError = error
        console.warn(`分片上传失败，重试 ${attempt + 1}/${maxRetries}:`, error)
        
        // 指数退避
        await this.delay(Math.pow(2, attempt) * 1000)
      }
    }
    
    throw lastError
  }

  /**
   * 完成上传
   */
  async completeUpload(sessionId) {
    return await completeLargeFileUploadApi(sessionId)
  }

  /**
   * 计算文件哈希（用于去重和完整性校验）
   */
  async calculateFileHash(file) {
    const sampleSize = Math.min(1024 * 1024, file.size) // 采样1MB
    const sampleData = await this.readFileChunk(file, 0, sampleSize)
    
    // 使用Web Crypto API计算SHA-256
    const hashBuffer = await crypto.subtle.digest('SHA-256', sampleData)
    const hashArray = Array.from(new Uint8Array(hashBuffer))
    return hashArray.map(b => b.toString(16).padStart(2, '0')).join('')
  }

  /**
   * 计算分片哈希
   */
  async calculateChunkHash(chunkData) {
    const hashBuffer = await crypto.subtle.digest('SHA-256', chunkData)
    const hashArray = Array.from(new Uint8Array(hashBuffer))
    return hashArray.map(b => b.toString(16).padStart(2, '0')).join('')
  }

  /**
   * 计算上传速度
   */
  calculateUploadSpeed(bytesUploaded, startTime) {
    const elapsedTime = (Date.now() - startTime) / 1000 // 秒
    const speedBps = bytesUploaded / elapsedTime // 字节/秒
    
    return {
      bps: speedBps,
      mbps: speedBps / (1024 * 1024),
      gbps: speedBps / (1024 * 1024 * 1024)
    }
  }

  /**
   * 延迟函数
   */
  delay(ms) {
    return new Promise(resolve => setTimeout(resolve, ms))
  }
}

/**
 * 信号量类，用于控制并发数
 */
class Semaphore {
  constructor(maxConcurrency) {
    this.maxConcurrency = maxConcurrency
    this.currentConcurrency = 0
    this.queue = []
  }

  async acquire() {
    return new Promise((resolve) => {
      if (this.currentConcurrency < this.maxConcurrency) {
        this.currentConcurrency++
        resolve(() => this.release())
      } else {
        this.queue.push(resolve)
      }
    })
  }

  release() {
    this.currentConcurrency--
    if (this.queue.length > 0) {
      const resolve = this.queue.shift()
      this.currentConcurrency++
      resolve(() => this.release())
    }
  }
}

/**
 * IQ数据实时流处理器
 */
class IqDataStreamProcessor {
  constructor() {
    this.websocket = null
    this.bufferSize = 1024 * 1024 // 1MB 缓冲区
    this.dataBuffer = new ArrayBuffer(this.bufferSize)
    this.dataView = new DataView(this.dataBuffer)
    this.bufferPosition = 0
    this.callbacks = new Map()
  }

  /**
   * 建立WebSocket连接
   */
  async connect(deviceId, config) {
    const { wsUrl } = establishWebSocketStreamApi(deviceId, config)
    
    return new Promise((resolve, reject) => {
      this.websocket = new WebSocket(wsUrl)
      this.websocket.binaryType = 'arraybuffer'
      
      this.websocket.onopen = () => {
        console.log('IQ数据流连接已建立')
        resolve()
      }
      
      this.websocket.onmessage = (event) => {
        this.handleStreamData(event.data)
      }
      
      this.websocket.onerror = (error) => {
        console.error('WebSocket错误:', error)
        reject(error)
      }
      
      this.websocket.onclose = () => {
        console.log('IQ数据流连接已关闭')
      }
    })
  }

  /**
   * 处理流数据
   */
  handleStreamData(data) {
    const uint8Array = new Uint8Array(data)
    
    // 写入缓冲区
    if (this.bufferPosition + uint8Array.length <= this.bufferSize) {
      const targetArray = new Uint8Array(this.dataBuffer, this.bufferPosition)
      targetArray.set(uint8Array)
      this.bufferPosition += uint8Array.length
    } else {
      // 缓冲区满，触发处理
      this.processBuffer()
      this.bufferPosition = 0
      
      // 重新写入
      const targetArray = new Uint8Array(this.dataBuffer, 0)
      targetArray.set(uint8Array)
      this.bufferPosition = uint8Array.length
    }
    
    // 触发数据回调
    this.triggerCallback('data', uint8Array)
  }

  /**
   * 处理缓冲区数据
   */
  processBuffer() {
    const processedData = new Uint8Array(this.dataBuffer, 0, this.bufferPosition)
    this.triggerCallback('buffer', processedData)
  }

  /**
   * 注册回调
   */
  on(event, callback) {
    if (!this.callbacks.has(event)) {
      this.callbacks.set(event, [])
    }
    this.callbacks.get(event).push(callback)
  }

  /**
   * 触发回调
   */
  triggerCallback(event, data) {
    const callbacks = this.callbacks.get(event)
    if (callbacks) {
      callbacks.forEach(callback => callback(data))
    }
  }

  /**
   * 断开连接
   */
  disconnect() {
    if (this.websocket) {
      this.websocket.close()
      this.websocket = null
    }
  }
}

// 导出工具类
export { LargeIqFileProcessor, IqDataStreamProcessor }

// 导入必要的API
import { 
  initLargeFileUploadApi, 
  uploadIqChunkApi, 
  completeLargeFileUploadApi,
  establishWebSocketStreamApi
} from '@/api/system/model.js'
