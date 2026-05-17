# -*- coding: utf-8 -*-

"""
这是一个 FastAPI 应用的简单示例，用于演示如何接收来自 Java 服务的 POST 请求并返回一个结构化的 JSON 响应。
该示例模拟了 `web28.py` 中与 `FeatureExtractionServiceImpl.java` 交互的部分。

如何运行此服务:
1. 确保您已安装所需库:
   pip install fastapi uvicorn numpy
2. 在终端中，导航到此文件所在的目录。
3. 运行以下命令启动服务:
   uvicorn java_python_demo:app --reload

服务启动后，它将在 http://127.0.0.1:8000 上监听请求。
"""

import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import List
import numpy as np

# --- 1. 定义数据模型 (Pydantic Models) ---
# 这些模型定义了API的输入和输出数据结构，FastAPI会用它们来做数据验证、序列化和生成文档。
# 命名和结构与您的 `web28.py` 和 Java 端代码保持一致。

# 对应 Java 端的 FeatureExtractionReqVO
class FeatureExtractionRequest(BaseModel):
    """
    这是从 Java 端接收的请求体结构。
    """
    modelType: str = Field(..., description="模型类型，例如: 'serial', 'net', 'bfx', 'vga'")
    filePath: str = Field(..., description="待分析的文件路径，由 Java 端传入")

# --- 以下是响应体的复杂嵌套结构 ---

class SignalData(BaseModel):
    """信号数据结构"""
    data: List[float] = Field(..., description="信号的浮点数数组")
    length: int = Field(..., description="信号数组的长度")

class MetricsData(BaseModel):
    """性能指标数据结构"""
    snr: float = Field(..., description="信噪比 (Signal-to-Noise Ratio)")
    mse: float = Field(..., description="均方误差 (Mean Squared Error)")
    psnr: float = Field(..., description="峰值信噪比 (Peak Signal-to-Noise Ratio)")
    si_sdr: float = Field(..., description="尺度不变信噪比 (Scale-Invariant Signal-to-Distortion Ratio)")

class MetricsComparison(BaseModel):
    """处理前后的性能指标对比"""
    before: MetricsData = Field(..., description="处理前指标")
    after: MetricsData = Field(..., description="处理后指标")

class FeatureExtractionResult(BaseModel):
    """特征提取的核心结果"""
    input_signal: SignalData = Field(..., description="输入的带噪信号")
    extracted_feature: SignalData = Field(..., description="提取/去噪后的特征信号")
    original_signal: SignalData = Field(..., description="原始参考信号 (如果可用)")
    metrics: MetricsComparison = Field(..., description="处理前后的性能指标对比")

# 对应 Java 端的 FeatureExtractionRespVO
class FeatureExtractionResponse(BaseModel):
    """
    这是返回给 Java 端的完整响应体结构。
    """
    status: str = "success"
    message: str
    modelType: str
    result: FeatureExtractionResult


# --- 2. 创建 FastAPI 应用实例 ---
app = FastAPI(
    title="Java-Python 交互演示服务",
    description="一个模拟接收文件处理请求并返回复杂结果的API",
    version="1.0.0"
)


# --- 3. 创建 API 端点 (Endpoint) ---
@app.post("/feature-extraction", response_model=FeatureExtractionResponse)
async def analyze_feature(request: FeatureExtractionRequest):
    """
    这个端点接收特征提取请求，模拟处理过程，并返回结果。

    - 路径: /feature-extraction
    - 方法: POST
    - 请求体: FeatureExtractionRequest
    - 响应体: FeatureExtractionResponse
    """
    # --- 打印从 Java 接收到的参数 ---
    print(f"--- 收到新的请求 ---")
    print(f"接收到的模型类型 (modelType): {request.modelType}")
    print(f"接收到的文件路径 (filePath): {request.filePath}")

    # --- 模拟文件处理和模型分析 ---
    # 在真实场景中，这里会调用您的模型来处理 `request.filePath` 指定的文件。
    # 这里我们只生成一些随机的模拟数据来填充响应。
    try:
        # 模拟生成一些信号数据
        # np.random.rand(50) 生成50个 [0,1) 之间的随机浮点数
        # .tolist() 将 numpy 数组转换为 python 列表，以便 pydantic 模型处理
        input_signal_data = np.random.rand(50).tolist()
        extracted_feature_data = (np.random.rand(50) * 0.5 + 0.25).tolist() # 模拟去噪后的信号
        original_signal_data = (np.sin(np.linspace(0, 2 * np.pi, 50)) * 0.5 + 0.5).tolist() # 模拟原始信号

        # 模拟生成性能指标
        metrics_before = MetricsData(snr=10.5, mse=0.8, psnr=20.1, si_sdr=8.2)
        metrics_after = MetricsData(snr=25.2, mse=0.2, psnr=35.5, si_sdr=22.7)

        # --- 构建完整的响应对象 ---
        # FastAPI 会自动将这个 Pydantic 对象转换为 JSON 字符串。
        response_data = FeatureExtractionResponse(
            message=f"成功处理文件: {request.filePath}",
            modelType=request.modelType,
            result=FeatureExtractionResult(
                input_signal=SignalData(data=input_signal_data, length=len(input_signal_data)),
                extracted_feature=SignalData(data=extracted_feature_data, length=len(extracted_feature_data)),
                original_signal=SignalData(data=original_signal_data, length=len(original_signal_data)),
                metrics=MetricsComparison(before=metrics_before, after=metrics_after)
            )
        )
        print("--- 请求处理完成，已发送响应 ---")
        return response_data

    except Exception as e:
        # 如果在处理过程中发生错误，可以返回一个 HTTP 异常
        print(f"[错误] 处理请求时发生异常: {e}")
        raise HTTPException(status_code=500, detail=f"服务器内部错误: {str(e)}")


# --- 4. 启动服务 ---
if __name__ == "__main__":
    # 这使得您可以直接通过 `python java_python_demo.py` 来运行此脚本。
    # uvicorn.run() 会启动一个本地开发服务器。
    #   - "java_python_demo:app": 指的是 `java_python_demo.py` 文件中的 `app` 对象。
    #   - host="0.0.0.0": 使服务可以被局域网内的其他机器访问（例如您的Java应用）。
    #   - port=8000: 指定服务运行在 8000 端口。
    #   - reload=True: 当代码文件被修改时，服务器会自动重启，方便开发。
    uvicorn.run("java_python_demo:app", host="0.0.0.0", port=8000, reload=True)
