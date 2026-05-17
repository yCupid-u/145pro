# main.py
# 版本 6.2: 应用了数据截断逻辑，并保留了计算性能优化
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Dict, Any, List, Optional
import threading
import time
import datetime
import os
from pathlib import Path
import logging
import numpy as np
import torch
import pandas as pd

# --- 日志和FastAPI应用实例等配置 ---
# (此部分保持不变)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler("../capture_service.log"), logging.StreamHandler()]
)
logger = logging.getLogger(__name__)
app = FastAPI(title="统一IQ信号智能分析服务", version="6.2")


# ... (其他FastAPI配置保持不变) ...

# --- Pydantic模型定义 ---
# (此部分保持不变)
class FeatureExtractRequest(BaseModel):
    file_path: str
    medium: str
    win_size: Optional[int] = None


class FeatureExtractResponse(BaseModel):
    status: str
    message: str
    file_path: str
    medium: str
    win_size: int
    data_length: int
    feature_count: int
    features: List[List[float]]


# --- 【已优化】特征计算函数 ---
# (此部分保持不变，继续使用优化后的版本)
def data_feature(data_time, win_size):
    win_num = len(data_time) // win_size
    if win_num == 0:
        return np.array([])
    reshaped_data = data_time[:win_num * win_size].reshape(win_num, win_size)
    df_mean = np.mean(reshaped_data, axis=1)
    df_var = np.var(reshaped_data, axis=1)
    df_std = np.std(reshaped_data, axis=1)
    df_rms = np.sqrt(df_mean ** 2 + df_std ** 2)
    abs_data = np.abs(reshaped_data)
    df_arv = np.mean(abs_data, axis=1)
    df_arv_safe = np.where(df_arv == 0, 1e-9, df_arv)
    df_rms_safe = np.where(df_rms == 0, 1e-9, df_rms)
    df_RMSA = np.mean(np.sqrt(abs_data), axis=1) ** 2
    df_RMSA_safe = np.where(df_RMSA == 0, 1e-9, df_RMSA)
    df_max = np.max(reshaped_data, axis=1)
    df_min = np.min(reshaped_data, axis=1)
    df_VPP = df_max - df_min
    df_Formfactor = df_rms / df_arv_safe
    df_Peakfactor = df_max / df_rms_safe
    df_Clearancefactor = df_VPP / df_RMSA_safe
    df_Impulsefactor = df_max / df_arv_safe

    feature_list = []
    for i in range(win_num):
        s = pd.Series(reshaped_data[i])
        df_skew = s.skew()
        df_kurt = s.kurt()
        feature_list.append([
            df_mean[i], df_var[i], df_skew, df_kurt, df_std[i],
            df_rms[i], df_RMSA[i], df_arv[i], df_VPP[i],
            df_Formfactor[i], df_Peakfactor[i],
            df_Clearancefactor[i], df_Impulsefactor[i]
        ])
    return np.array(feature_list)


# --- API Endpoints ---
# ... (其他API保持不变) ...

@app.post("/api/feature/extract", tags=["特征提取"], response_model=FeatureExtractResponse)
def extract_features(request: FeatureExtractRequest):
    """
    从IQ数据文件中提取时间序列特征 (已应用数据截断逻辑)
    """
    try:
        # 1. 验证文件存在
        file_path = request.file_path
        if not os.path.exists(file_path):
            raise HTTPException(status_code=404, detail=f"文件不存在: {file_path}")

        # 2. 读取IQ数据
        logger.info(f"开始读取文件: {file_path}")
        data = np.fromfile(file_path, dtype=np.float32)
        logger.info(f"文件读取完毕，原始IQ点数: {len(data)}")

        # 3. 提取时间序列数据
        data_time = data[::2]
        logger.info(f"提取时间序列后，原始点数: {len(data_time)}")

        # 4. 【关键修改】根据介质类型对数据进行截断
        medium = request.medium
        if medium == '被复线':
            data_time = data_time[:8192]
            logger.info(f"应用截断规则 -> '被复线', 处理点数: {len(data_time)}")
        elif medium == '网线' or medium == '1':  # 兼容旧的 '1'
            data_time = data_time[:40000]
            logger.info(f"应用截断规则 -> '网线', 处理点数: {len(data_time)}")
        elif medium == '串行通信线':
            data_time = data_time[:65536]
            logger.info(f"应用截断规则 -> '串行通信线', 处理点数: {len(data_time)}")
        elif medium == '电力线':
            # 电力线同时应用截断和下采样
            data_time = data_time[:1000000]  # 先截断到最多100万个点
            data_time = data_time[:80000 * 12:12]  # 再进行下采样
            logger.info(f"应用截断和下采样规则 -> '电力线', 处理点数: {len(data_time)}")

        if len(data_time) == 0:
            raise HTTPException(status_code=400, detail="数据截断或提取后，数据长度为0")

        # 5. 确定窗口大小
        win_size = request.win_size
        if win_size is None:
            medium_win_map = {
                '被复线': 64, '网线': 200, '串行通信线': 512, '电力线': 400, '1': 200
            }
            if medium not in medium_win_map:
                raise HTTPException(status_code=400, detail=f"不支持的介质类型: {medium}")
            win_size = medium_win_map[medium]
        logger.info(f"使用窗口大小: {win_size}, 介质类型: {medium}")

        # 6. 计算特征
        logger.info("开始计算特征...")
        start_time = time.time()
        feature_array = data_feature(data_time, win_size)
        logger.info(f"特征计算完毕，耗时: {time.time() - start_time:.2f}s")

        if len(feature_array) == 0:
            raise HTTPException(status_code=400, detail=f"特征计算失败，窗口数量为0")

        # 7. 构造响应
        return FeatureExtractResponse(
            status="success",
            message=f"特征提取成功（窗口数量: {len(feature_array)}）",
            file_path=file_path,
            medium=medium,
            win_size=win_size,
            data_length=len(data_time),  # 返回截断后的数据长度
            feature_count=len(feature_array),
            features=feature_array.tolist()
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"特征提取失败: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"特征提取失败: {str(e)}")


# --- 程序入口 ---
if __name__ == "__main__":
    # ...
    uvicorn.run(app, host="0.0.0.0", port=5000)
