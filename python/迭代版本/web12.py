# main.py
# 版本 6.0: 移除数据库操作，将元数据通过API返回给Java端处理
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field
from typing import Dict, Any, List, Optional
import threading
import time
import datetime
import os
from pathlib import Path
import logging
import numpy as np
import torch
import pandas as pd  # 新增：用于特征计算
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
# --- 导入 cam_interface 中的 Grad-CAM 相关函数和Pydantic模型
# 确保 cam_interface.py 中包含了 doSerialModel, doNetModel, doBfxModel, doVGAModel
# 并且 SignalData 和 GradCAMResult 在 cam_interface.py 中定义
from model.cam_interface import doSerialModel, doNetModel, doBfxModel, doVGAModel

# --- 导入真实的设备API ---
try:
    from smdevice.sm_api import *
except ImportError:
    # 如果 smdevice 包不存在，则从当前目录导入 sm_api (用于本地测试)
    from smdevice.sm_api import *

# --- 导入AI模型处理模块 ---
try:
    from layer1_classifier import CableTypeClassifier, predict_single_cable_type
    # 【注意】这里导入的是模型类 (SM, BM, NM) 和 SVG 生成函数 (generate_serial_svg, generate_bfx_svg, generate_network_svg)
    # 请确保这些文件 (serial_rec.py, Recognize_bfx.py, Recognize_Network.py) 存在且定义了这些内容
    from serial_rec import SM, generate_serial_svg
    from Recognize_bfx import BM as BfxModel, generate_bfx_svg
    from Recognize_Network import NM as NetModel, generate_network_svg
    # 如果有VGA模型，也要从对应模块导入
    # from your_vga_model_module import VM as VGAModel, generate_vga_svg
except ImportError as e:
    print(f"错误：无法导入AI模型处理模块或模型类: {e}。请确保相关文件存在。")
    exit()


# --- 依赖的数据处理函数 ---
# 请确保您的项目中已经包含了这些函数，或者将它们一同复制过去。
# (这些函数是从您提供的 noise_interface.py 中重构而来的)
import numpy as np
import pandas as pd
try:
    import torch
except ImportError:
    print("警告: PyTorch未安装。特征提取接口将使用模拟数据。")
    torch = None # type: ignore
from sklearn.metrics import mean_squared_error

# --- 新增：时间序列转FFT的工具函数（从calc_curve中提取）---
def time2fft(time_data, iq_data):
    """简化的FFT转换函数（实际实现需根据业务补充）"""
    # 此处仅为示例，实际应根据原始calc_curve中的实现补充
    fft_size = len(time_data)
    fft_data = np.fft.fft(iq_data, fft_size)
    return np.abs(fft_data)[:fft_size // 2]


# --- 日志配置 ---
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler("../capture_service.log"), logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

# --- FastAPI 应用实例 ---
app = FastAPI(title="统一IQ信号智能分析服务", version="6.0")

# --- 静态文件目录配置 ---
OUTPUT_DIR = "../outputs"
os.makedirs(OUTPUT_DIR, exist_ok=True)
app.mount(f"/{OUTPUT_DIR}", StaticFiles(directory=OUTPUT_DIR), name="outputs")

# --- 全局状态管理 ---
TASK_MANAGER: Dict[str, Dict[str, Any]] = {}
GLOBAL_DEVICE_HANDLE: int = -1
MODELS: Dict[str, Any] = {}  # 统一使用 MODELS 字典存储加载的模型实例



FEATURE_MODELS: Dict[str, Any] = {} # 【新增】专门用于存储特征提取（去噪）模型

# --- 模型路径定义 ---
# 特征提取（去噪）模型的路径
FE_MODEL_BASE_PATH = "../model/noise"  #【重要】确保路径是 model (单数)
MODEL_PATHS_FE = {
    "serial": os.path.join(FE_MODEL_BASE_PATH, "SerialModel/model_epoch34.pth"),
    "net": os.path.join(FE_MODEL_BASE_PATH, "NetModel/model_epoch49.pth"),
    "bfx": os.path.join(FE_MODEL_BASE_PATH, "BfxModel/model_epoch47.pth"),
    "vga": os.path.join(FE_MODEL_BASE_PATH, "VGAModel/model_epoch25.pth"),
}
# --- 导入和加载AI模型 ---
try:
    logger.info("正在加载AI模型...")
    # --- 第一层模型加载 ---
    layer1_model = CableTypeClassifier(num_classes=5)
    layer1_model.load_state_dict(torch.load("../model/4linesSort.pt", map_location="cpu"))
    layer1_model.eval()
    MODELS['layer1_cable_type'] = layer1_model
    logger.info("第一层分类模型 (4linesSort.pt) 加载成功!")

    # --- 第二层模型加载 ---
    serial_model = SM()
    serial_model.load_state_dict(torch.load("../model/secondLayer/com/SE_5fold.pt", map_location="cpu"))
    serial_model.eval()
    MODELS['layer2_serial'] = serial_model
    logger.info("串行线模型 (SE_5fold.pt) 加载成功!")

    bfx_model = BfxModel()
    bfx_model.load_state_dict(torch.load("../model/secondLayer/bfx/SE_5fold_new.pt", map_location="cpu"))
    bfx_model.eval()
    MODELS['layer2_bfx'] = bfx_model
    logger.info("被复线模型 (BfxModel/SE_5fold_new.pt) 加载成功!")

    net_model = NetModel()
    net_model.load_state_dict(torch.load("../model/secondLayer/net/SE_5fold_new.pt", map_location="cpu"))
    net_model.eval()
    MODELS['layer2_network'] = net_model
    logger.info("网线模型 (NetModel/SE_5fold_new.pt) 加载成功!")

    # TODO: 如果有 VGA 模型，也要在这里加载
    # vga_model = VGAModel()
    # vga_model.load_state_dict(torch.load("path/to/vga_model.pt", map_location="cpu"))
    # vga_model.eval()
    # MODELS['layer2_vga'] = vga_model
    # 加载特征提取（去噪）模型
    for model_name, model_path in MODEL_PATHS_FE.items():
        if os.path.exists(model_path):
            FEATURE_MODELS[model_name] = torch.load(model_path, map_location="cpu")
            FEATURE_MODELS[model_name].eval()  # 设置为评估模式
            logger.info(f"特征提取模型 '{model_name}' ({model_path}) 加载成功!")
        else:
            logger.error(f"特征提取模型文件未找到: {model_path}")


except Exception as e:
    logger.error(f"模型加载时发生严重错误: {e}", exc_info=True)
    exit()


# ---------------------------------------------------------------------------
# 2. 定义API的请求和响应数据结构 (Pydantic模型)
# ---------------------------------------------------------------------------
class BatchRequest(BaseModel):
    iq_file_paths: List[str]


class Layer1ResponseItem(BaseModel):
    file_path: str
    cable_type: str
    confidence: float


class Layer2Response(BaseModel):
    svg_url: str
    message: str


# --- 特征提取接口的请求和响应模型 ---
class FeatureExtractRequest(BaseModel):
    file_path: str  # IQ数据文件路径
    medium: str  # 介质类型：被复线、网线、串行通信线、电力线
    win_size: Optional[int] = None  # 可选：窗口大小，不指定则按介质自动选择


class FeatureExtractResponse(BaseModel):
    status: str
    message: str
    file_path: str
    medium: str
    win_size: int
    data_length: int  # 原始时间序列数据长度
    feature_count: int  # 特征窗口数量
    features: List[List[float]]  # 特征数组（每个窗口13个特征）


# --- 介质特征筛选接口的响应模型 ---
class MediumFeatureResponse(BaseModel):
    status: str
    message: str
    file_path: str
    medium: str
    selected_features: List[str]  # 筛选的特征名称
    feature_values: List[List[float]]  # 筛选的特征值



# 【定义】SignalData
class SignalData(BaseModel):
    """信号数据模型"""
    data: List[float]  # 信号数据点
    length: int        # 数据长度

# 【定义】GradCAMResult
class GradCAMResult(BaseModel):
    """Grad-CAM分析结果模型"""
    input_signal: SignalData     # 输入带噪信号
    original_signal: SignalData  # 原始信号
    cam_curve: SignalData        # 热力曲线数据

# --- Grad-CAM接口的数据模型 ---
class GradCAMRequest(BaseModel):
    filePath: str  # CSV文件路径
    modelType: str  # 模型类型：serial, net, bfx, vga


class GradCAMResponse(BaseModel):
    status: str
    message: str
    modelType: str
    result: Optional[GradCAMResult] = None  # 直接返回 GradCAMResult 类型


# --- 模型处理函数映射 (指向 cam_interface 中的 doXxxModel 函数) ---
MODEL_PROCESSORS = {
    "serial": doSerialModel,
    "net": doNetModel,
    "bfx": doBfxModel,
    "vga": doVGAModel
}

# --- 从 noise_interface.py 提取并重构的核心逻辑 ---

# 假设模型文件位于项目的 'model/noise' 目录下
# 在实际部署时，请确保这些路径是正确的
MODEL_BASE_PATH = "../model/noise"
SERIAL_MODEL_PATH = os.path.join(MODEL_BASE_PATH, "SerialModel/model_epoch34.pth")
NET_MODEL_PATH = os.path.join(MODEL_BASE_PATH, "NetModel/model_epoch49.pth")
BFX_MODEL_PATH = os.path.join(MODEL_BASE_PATH, "BfxModel/model_epoch47.pth")
VGA_MODEL_PATH = os.path.join(MODEL_BASE_PATH, "VGAModel/model_epoch25.pth")


# --- 数据处理核心函数 (已优化和验证) ---
def normalize(data):
    y = data - np.mean(data)
    max_val = np.max(np.abs(y))
    return y / max_val if max_val > 0 else y

def split(data, sample_length=10000):
    data = data.T
    result_data = [data[i * sample_length:(i + 1) * sample_length] for i in range(len(data) // sample_length)]
    return np.array(result_data)

def concatenate(denoised_data):
    if len(denoised_data) == 0: return np.array([])
    return np.concatenate(denoised_data, axis=0).flatten()

def denoise_with_model(split_data, model: torch.nn.Module):
    denoised_data = []
    for segment in split_data:
        segment_tensor = torch.from_numpy(segment.reshape(1, 1, -1)).to(torch.float32)
        with torch.no_grad():
            denoised_segment = model(segment_tensor)
        denoised_data.append(denoised_segment.cpu().numpy().squeeze())
    return denoised_data

def si_sdr(ref, est):
    ref_energy = np.sum(ref ** 2)
    if ref_energy == 0: return 0.0
    alpha = np.sum(est * ref) / ref_energy
    target = alpha * ref
    noise = est - target
    noise_energy = np.sum(noise ** 2)
    return 10 * np.log10(np.sum(target ** 2) / noise_energy) if noise_energy > 0 else 100.0

def calculate_metrics(noisy, clean, denoised):
    mse_before = mean_squared_error(clean, noisy)
    mse_after = mean_squared_error(clean, denoised)
    sum_sq_err_before = np.sum((noisy - clean) ** 2)
    sum_sq_err_after = np.sum((denoised - clean) ** 2)
    sum_sq_clean = np.sum(clean ** 2)
    return {
        'before': {'snr': 10 * np.log10(sum_sq_clean / sum_sq_err_before) if sum_sq_err_before > 0 else 100.0,
                   'mse': mse_before,
                   'psnr': 20 * np.log10(np.max(np.abs(clean)) / np.sqrt(mse_before)) if mse_before > 0 else 100.0,
                   'si_sdr': si_sdr(clean, noisy)},
        'after': {'snr': 10 * np.log10(sum_sq_clean / sum_sq_err_after) if sum_sq_err_after > 0 else 100.0,
                  'mse': mse_after,
                  'psnr': 20 * np.log10(np.max(np.abs(clean)) / np.sqrt(mse_after)) if mse_after > 0 else 100.0,
                  'si_sdr': si_sdr(clean, denoised)}
    }




# 1. 添加 Pydantic 数据模型
class SignalData(BaseModel):
    data: List[float] = Field(..., description="信号数据点列表")
    length: int = Field(..., description="信号数据点长度")

class FeatureExtractionRequest(BaseModel):
    modelType: str = Field(..., description="模型类型: serial, net, bfx, vga")
    filePath: str = Field(..., description="待分析的CSV文件路径")

class MetricsData(BaseModel):
    snr: float = Field(..., description="信噪比 (Signal-to-Noise Ratio)")
    mse: float = Field(..., description="均方误差 (Mean Squared Error)")
    psnr: float = Field(..., description="峰值信噪比 (Peak Signal-to-Noise Ratio)")
    si_sdr: float = Field(..., description="尺度不变信噪比 (Scale-Invariant Signal-to-Distortion Ratio)")

class MetricsComparison(BaseModel):
    before: MetricsData = Field(..., description="处理前指标")
    after: MetricsData = Field(..., description="处理后指标")

class FeatureExtractionResult(BaseModel):
    input_signal: SignalData = Field(..., description="输入的带噪信号")
    extracted_feature: SignalData = Field(..., description="提取/去噪后的特征信号")
    original_signal: SignalData = Field(..., description="原始参考信号")
    metrics: MetricsComparison = Field(..., description="处理前后的性能指标对比")

class FeatureExtractionResponse(BaseModel):
    status: str = "success"
    message: str
    modelType: str
    result: FeatureExtractionResult

# # 2. 定义模型路径映射
# MODEL_PATHS_FE = {
#     "serial": SERIAL_MODEL_PATH,
#     "net": NET_MODEL_PATH,
#     "bfx": BFX_MODEL_PATH,
#     "vga": VGA_MODEL_PATH,
# }




# --- 特征计算函数（原data_feature）---
def data_feature(data_time, win_size):
    # win_size = 64
    win_num = len(data_time) // win_size
    feature_list = []
    for i in range(win_num):
        data = data_time[i * win_size: (i + 1) * win_size]
        s = pd.Series(data)
        # 1、均值
        df_mean = data.mean()
        # 2、方差
        df_var = data.var()
        # 3、偏度
        df_skew = s.skew()
        # 4、峭度
        df_kurt = s.kurt()
        # 5、标准差
        df_std = data.std()
        # 6、均方根
        df_rms = np.sqrt(pow(df_mean, 2) + pow(df_std, 2))
        # 7、方根幅值
        df_RMSA = ((np.sqrt(abs(data))).mean()) ** 2
        # 8、整流平均值（绝对平均值）
        df_arv = (abs(data)).mean()
        # 9、峰峰值
        df_VPP = max(data) - min(data)
        # 10、波形因子
        df_Formfactor = df_rms / ((abs(data)).mean()) if ((abs(data)).mean() != 0) else 0
        # 11、峰值因子
        df_Peakfactor = (max(data)) / df_rms if (df_rms != 0) else 0
        # 12、裕度因子
        df_Clearancefactor = df_VPP / (df_RMSA) if (df_RMSA != 0) else 0
        # 13、脉冲因子
        df_Impulsefactor = (max(data)) / df_arv if (df_arv != 0) else 0
        feature_list.append([df_mean, df_var, df_skew, df_kurt, df_std, df_rms, df_RMSA, df_arv, df_VPP,
                             df_Formfactor, df_Peakfactor, df_Clearancefactor, df_Impulsefactor])
    return np.array(feature_list)
# --- Pydantic 数据模型 ---
class CaptureParams(BaseModel):
    center_freq: float = 350e3
    decimation: int = 1
    bandwidth: float = 500e3
    samples_per_capture: int = 3125000
    reference_level: float = -20
    filename: str = "capture"
    signal_type: str = "串行线"
    base_dir: str = "../iq_data"


# --- 文件操作函数 (已修改) ---
def save_iq_data(iq_data: np.ndarray, params: CaptureParams):
    """
    将IQ数据保存到文件，并返回文件元数据。
    不再进行数据库插入。
    """
    dir_path = Path(
        params.base_dir) / f"sm200c_iq_{params.filename}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"
    dir_path.mkdir(parents=True, exist_ok=True)
    file_path = dir_path / f"iq_capture_{params.filename}.iq"
    try:
        with open(file_path, 'wb') as f:
            iq_data.tofile(f)
        file_size_bytes = file_path.stat().st_size
        sample_count = len(iq_data)
        logger.info(f"IQ 数据保存成功! 路径: {file_path}, 大小: {file_size_bytes / (1024 * 1024):.2f} MB")
        # 返回文件元数据
        return {
            "file_path": str(file_path.absolute()),
            "file_size": file_size_bytes,
            "sample_count": sample_count
        }
    except Exception as e:
        logger.error(f"保存IQ数据时出错: {e}")
        raise e


def downsample_data(data: np.ndarray, max_points: int = 2000) -> np.ndarray:
    if len(data) > max_points:
        logger.info(f"数据降采样：将 {len(data)} 个点降至 {max_points} 个点。")
        indices = np.linspace(0, len(data) - 1, max_points, dtype=int)
        return data[indices]
    return data


def process_feature_extraction(file_path: str, model: torch.nn.Module):
    if not os.path.exists(file_path): raise FileNotFoundError(f"数据文件不存在: {file_path}")

    # --- 步骤 1: 【终极优化】智能读取CSV文件头部 ---
    # 预估需要读取的行数：处理10%的数据，但最多不超过一个相对合理的数量（例如50万行），
    # 这样可以避免因文件过大而导致内存溢出或读取时间过长。
    # 假设一行约15字节，50万行约7.5MB，读取速度很快。
    PROCESSING_PERCENTAGE = 0.1
    MAX_ROWS_TO_ESTIMATE = 500000
    try:
        # 尝试快速获取总行数来估算，如果失败则使用最大估算值
        total_rows = sum(1 for _ in open(file_path)) - 1  # 减去表头
        rows_to_read = int(total_rows * PROCESSING_PERCENTAGE)
    except Exception:
        total_rows = "未知（估算）"
        rows_to_read = MAX_ROWS_TO_ESTIMATE

    # 确保至少读取10000行用于处理
    rows_to_read = max(rows_to_read, 10000)
    # 同时设定一个上限，防止读取过多
    rows_to_read = min(rows_to_read, MAX_ROWS_TO_ESTIMATE)

    logger.info(f"智能读取: 准备从文件头部读取 {rows_to_read} 行 (总行数: {total_rows})。")
    try:
        data = pd.read_csv(file_path, usecols=[0, 1], nrows=rows_to_read)
        data_col0, data_col1 = np.array(data.iloc[:, 0]), np.array(data.iloc[:, 1])
    except Exception as e:
        raise ValueError(f"读取或解析CSV文件失败: {e}")

    # --- 步骤 2: 准备模型输入 ---
    noisy, original = normalize(data_col0), normalize(data_col1)
    split_data = np.array(split(noisy))
    if split_data.size == 0: raise ValueError(f"读取的数据不足以进行处理（少于10000个点）。")

    # --- 步骤 3: 模型推理 ---
    denoised_segments = denoise_with_model(split_data, model)
    denoised = concatenate(denoised_segments)

    # --- 步骤 4: 计算指标 (在降采样前) ---
    final_len = len(denoised)
    metrics = calculate_metrics(noisy[:final_len], original[:final_len], denoised)

    # --- 步骤 5: 降采样以减小响应体积 ---
    downsampled_input = downsample_data(noisy[:final_len])
    downsampled_feature = downsample_data(denoised)
    downsampled_original = downsample_data(original[:final_len])

    return {
        "input_signal": downsampled_input,
        "extracted_feature": downsampled_feature,
        "original_signal": downsampled_original,
        "metrics": metrics
    }













# --- 核心采集线程函数 (已修改) ---
def capture_worker(task_id: str, params: CaptureParams):
    global TASK_MANAGER, GLOBAL_DEVICE_HANDLE
    stop_event = TASK_MANAGER[task_id]['stop_event']
    handle = GLOBAL_DEVICE_HANDLE

    try:
        if handle == -1:
            raise Exception("设备未连接或句柄无效。请先连接设备。")

        logger.info(f"[任务 {task_id}] 使用全局设备句柄: {handle} 开始采集")

        sm_set_IQ_center_freq(handle, params.center_freq)
        sm_set_IQ_sample_rate(handle, params.decimation)
        sm_set_IQ_bandwidth(handle, SM_TRUE, params.bandwidth)
        sm_set_ref_level(handle, params.reference_level)
        sm_configure(handle, SM_MODE_IQ)

        total_samples = params.samples_per_capture
        chunk_size = total_samples // 10 if total_samples >= 10 else total_samples
        if chunk_size == 0 and total_samples > 0:
            chunk_size = total_samples

        all_iq_data_chunks = []
        if total_samples > 0:
            num_chunks = (total_samples + chunk_size - 1) // chunk_size
            for i in range(num_chunks):
                if stop_event.is_set():
                    TASK_MANAGER[task_id].update({'status': 'stopped', 'message': '任务已被用户手动停止。'})
                    return

                current_chunk_samples = min(chunk_size, total_samples - len(
                    np.concatenate(all_iq_data_chunks) if all_iq_data_chunks else []))
                if current_chunk_samples <= 0:
                    break

                status = sm_get_IQ(handle, current_chunk_samples, SM_FALSE, SM_FALSE)
                iq_chunk = np.frombuffer(status["iq_buf"], dtype=np.float32).view(np.complex64)
                all_iq_data_chunks.append(iq_chunk)

                collected_samples = sum(len(c) for c in all_iq_data_chunks)
                progress = int((collected_samples / total_samples) * 100)
                TASK_MANAGER[task_id].update({'progress': progress, 'message': f"采集中... {progress}%"})

        file_metadata = None
        if all_iq_data_chunks:
            final_iq_data = np.concatenate(all_iq_data_chunks)
            # 保存文件并获取元数据
            file_metadata = save_iq_data(final_iq_data, params)

        # 更新任务状态为完成，并附带文件元数据
        completion_data = {
            'status': 'completed',
            'progress': 100,
            'message': '采集成功完成。'
        }
        if file_metadata:
            completion_data.update(file_metadata)

        TASK_MANAGER[task_id].update(completion_data)

    except Exception as e:
        error_msg = f"采集过程中发生错误: {e}"
        logger.error(f"[任务 {task_id}] {error_msg}")
        TASK_MANAGER[task_id].update({'status': 'failed', 'message': error_msg})
    finally:
        logger.info(f"[任务 {task_id}] 采集线程已结束。设备保持连接状态。")


# --- API Endpoints ---

@app.post("/api/device/connect", tags=["设备管理"])
def connect_device_api():
    global GLOBAL_DEVICE_HANDLE
    if GLOBAL_DEVICE_HANDLE != -1:
        logger.warning("设备已连接，无需重复连接。")
        return {"status": "success", "message": "设备已连接。"}

    try:
        logger.info("尝试以网络方式连接设备...")
        status = sm_open_networked_device(SM_ADDR_ANY, SM_DEFAULT_ADDR, SM_DEFAULT_PORT)

        if status.get("status") != 0:  # SM_OK is 0
            logger.warning(f"网络连接失败 ({status.get('status')})，尝试以USB方式连接设备...")
            status = sm_open_device()

        if status.get("status") != 0:  # SM_OK is 0
            raise HTTPException(status_code=500, detail=f"无法连接设备，SDK返回错误码: {status.get('status')}")

        GLOBAL_DEVICE_HANDLE = status["device"]
        logger.info(f"设备连接成功，句柄: {GLOBAL_DEVICE_HANDLE}")
        return {"status": "success", "message": "设备连接成功。"}
    except Exception as e:
        logger.error(f"设备连接失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"设备连接失败: {e}")


@app.post("/api/device/disconnect", tags=["设备管理"])
def disconnect_device_api():
    global GLOBAL_DEVICE_HANDLE
    if GLOBAL_DEVICE_HANDLE == -1:
        logger.warning("设备未连接，无需断开。")
        return {"status": "success", "message": "设备未连接。"}

    try:
        sm_close_device(GLOBAL_DEVICE_HANDLE)
        logger.info(f"设备句柄 {GLOBAL_DEVICE_HANDLE} 已断开。")
        GLOBAL_DEVICE_HANDLE = -1
        return {"status": "success", "message": "设备断开成功。"}
    except Exception as e:
        logger.error(f"设备断开失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"设备断开失败: {e}")


@app.post("/api/capture/start", tags=["采集控制"], status_code=202)
def start_capture_task(params: CaptureParams):
    task_id = f"task_{datetime.datetime.now().strftime('%Y%m%d%H%M%S%f')}"
    TASK_MANAGER[task_id] = {
        'status': 'running', 'progress': 0, 'message': '任务已启动，正在初始化...',
        'stop_event': threading.Event(), 'params': params.dict()
    }
    thread = threading.Thread(target=capture_worker, args=(task_id, params))
    thread.start()
    return {"status": "accepted", "message": "采集任务已启动", "task_id": task_id}


@app.get("/api/capture/status/{task_id}", tags=["采集控制"])
def get_task_status(task_id: str):
    task = TASK_MANAGER.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="未找到指定的任务ID")

    # 构造基础响应
    response_data = {
        "task_id": task_id,
        "status": task.get('status'),
        "progress": task.get('progress'),
        "message": task.get('message')
    }
    # 如果任务完成，附加上下文元数据
    if task.get('status') == 'completed':
        response_data.update({
            "file_path": task.get("file_path"),
            "file_size": task.get("file_size"),
            "sample_count": task.get("sample_count")
        })
    return response_data


# --- 特征提取接口 ---
@app.post("/api/feature/extract", tags=["特征提取"], response_model=FeatureExtractResponse)
def extract_features(request: FeatureExtractRequest):
    """
    从IQ数据文件中提取时间序列特征
    - 根据介质类型自动选择窗口大小（被复线:64, 网线:200, 串行通信线:512, 电力线:400）
    - 支持手动指定窗口大小（win_size参数）
    """
    try:
        # 1. 验证文件存在
        file_path = request.file_path
        if not os.path.exists(file_path):
            raise HTTPException(status_code=404, detail=f"文件不存在: {file_path}")

        # 2. 读取IQ数据（int16类型）
        try:
            data = np.fromfile(file_path, dtype=np.int16)
            logger.info(f"成功读取文件: {file_path}, 数据长度: {len(data)}")
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"文件读取失败: {str(e)}")

        # 3. 提取时间序列数据（取偶数索引，参考calc_curve中的data_time = data[::2]）
        data_time = data[::2]  # 时间序列数据
        if len(data_time) == 0:
            raise HTTPException(status_code=400, detail="提取时间序列数据失败，数据长度为0")

        # 4. 处理电力线介质的数据下采样（参考calc_curve）
        if request.medium == '电力线':
            data_time = data_time[:80000 * 12:12]  # 电力线特殊处理
            logger.info(f"电力线数据下采样后长度: {len(data_time)}")

        # 5. 确定窗口大小（优先使用用户指定，否则按介质自动选择）
        medium = request.medium
        win_size = request.win_size
        if win_size is None:
            medium_win_map = {
                '被复线': 64,
                '网线': 200,
                '串行通信线': 512,
                '电力线': 400
            }
            if medium not in medium_win_map:
                raise HTTPException(status_code=400,
                                    detail=f"不支持的介质类型: {medium}，支持的类型: {list(medium_win_map.keys())}")
            win_size = medium_win_map[medium]
        logger.info(f"使用窗口大小: {win_size}, 介质类型: {medium}")

        # 6. 计算特征
        # 【依赖】data_feature 函数，确保其在 main.py 中定义或已导入
        feature_array = data_feature(data_time, win_size)
        if len(feature_array) == 0:
            raise HTTPException(status_code=400,
                                detail=f"特征计算失败，窗口数量为0（数据长度: {len(data_time)}, 窗口大小: {win_size}）")

        # 7. 构造响应
        return FeatureExtractResponse(
            status="success",
            message=f"特征提取成功（窗口数量: {len(feature_array)}）",
            file_path=file_path,
            medium=medium,
            win_size=win_size,
            data_length=len(data_time),
            feature_count=len(feature_array),
            features=feature_array.tolist()  # 转换为列表便于JSON序列化
        )

    except HTTPException:
        raise  # 直接抛出已定义的HTTP异常
    except Exception as e:
        logger.error(f"特征提取失败: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"特征提取失败: {str(e)}")


# --- 介质特征筛选接口 ---
@app.post("/api/feature/medium", tags=["特征提取"], response_model=MediumFeatureResponse)
def get_medium_features(request: FeatureExtractRequest):
    """
    根据介质类型筛选并返回特定的三个特征
    - 被复线: 峰峰值、裕度因子、标准差
    - 网线: 峰峰值、波形因子、峰值因子
    - 串行通信线: 标准差、均方根、整流平均值
    - 电力线: 方根幅值、峭度、波形因子
    """
    try:
        # 1. 先调用已有的特征提取接口获取全部特征
        feature_response = extract_features(request)

        # 2. 定义介质类型到特征名称的映射
        medium_feature_map = {
            '被复线': ['峰峰值', '裕度因子', '标准差'],
            '网线': ['峰峰值', '波形因子', '峰值因子'],
            '串行通信线': ['标准差', '均方根', '整流平均值'],
            '电力线': ['方根幅值', '峭度', '波形因子']
        }

        # 3. 验证介质类型
        if request.medium not in medium_feature_map:
            raise HTTPException(status_code=400, detail=f"不支持的介质类型: {request.medium}")

        # 4. 获取对应介质的特征名称列表
        selected_feature_names = medium_feature_map[request.medium]

        # 5. 定义特征名称到索引的映射
        all_feature_names = [
            '均值', '方差', '偏度', '峭度', '标准差', '均方根', '方根幅值',
            '整流平均值', '峰峰值', '波形因子', '峰值因子', '裕度因子', '脉冲因子'
        ]

        # 6. 筛选特征值
        feature_indices = [all_feature_names.index(name) for name in selected_feature_names]
        selected_features = [
            [window_features[i] for i in feature_indices]
            for window_features in feature_response.features
        ]

        # 7. 构造响应
        return MediumFeatureResponse(
            status="success",
            message=f"成功筛选出 {request.medium} 的特征",
            file_path=feature_response.file_path,
            medium=feature_response.medium,
            selected_features=selected_feature_names,
            feature_values=selected_features
        )

    except HTTPException:
        raise  # 直接抛出已定义的HTTP异常
    except Exception as e:
        logger.error(f"介质特征筛选失败: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"介质特征筛选失败: {str(e)}")


# --- Grad-CAM分析接口 ---
# --- Grad-CAM分析接口 ---
@app.post("/api/grad_cam/analyze", tags=["Grad-CAM分析"], response_model=GradCAMResponse)
def analyze_grad_cam(request: GradCAMRequest, http_request: Request):
    """
    调用Grad-CAM工具函数生成信号热力图
    - 支持四种模型类型：serial（串行线）、net（网线）、bfx（被复线）、vga（VGA线）
    - 输入为包含带噪信号和原始信号的CSV文件路径
    """
    try:
        # 1. 验证模型类型
        if request.modelType not in MODEL_PROCESSORS:
            raise HTTPException(
                status_code=400,
                detail=f"不支持的模型类型: {request.modelType}，支持类型: {list(MODEL_PROCESSORS.keys())}"
            )

        # 2. 验证文件存在性
        if not os.path.exists(request.filePath):
            raise HTTPException(status_code=404, detail=f"文件不存在: {request.filePath}")

        # 3. 调用对应的处理函数 (这些函数现在返回 numpy 数组的字典)
        processor = MODEL_PROCESSORS[request.modelType]
        result_data_np = processor(request.filePath)  # result_data_np 是一个字典，包含 numpy.ndarray

        if not all(key in result_data_np for key in ["input_signal", "original_signal", "cam_curve"]):
            raise HTTPException(status_code=500, detail=f"{request.modelType}模型返回格式异常")

        # 4. 构建 GradCAMResult 实例
        # 重要的修改在这里：直接传递字典给 SignalData 的构造函数，而不是先创建 SignalData 实例再传递
        grad_cam_result = GradCAMResult(
            input_signal={
                "data": result_data_np["input_signal"].tolist(),
                "length": len(result_data_np["input_signal"])
            },
            original_signal={
                "data": result_data_np["original_signal"].tolist(),
                "length": len(result_data_np["original_signal"])
            },
            cam_curve={
                "data": result_data_np["cam_curve"].tolist(),
                "length": len(result_data_np["cam_curve"])
            }
        )

        return GradCAMResponse(
            status="success",
            message=f"{request.modelType}模型Grad-CAM分析完成",
            modelType=request.modelType,
            result=grad_cam_result,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Grad-CAM分析失败: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"处理失败: {str(e)}")

# --- AI模型推理接口 (保持不变) ---
@app.post("/predict/cable_type_batch", response_model=List[Layer1ResponseItem])
async def predict_cable_type_batch(request: BatchRequest):
    model = MODELS.get('layer1_cable_type')
    if model is None:
        raise HTTPException(status_code=500, detail="第一层分类模型未加载")

    results = []
    for path in request.iq_file_paths:
        prediction = predict_single_cable_type(path, model)
        results.append({
            "file_path": path,
            "cable_type": prediction["cable_type"],
            "confidence": prediction["confidence"]
        })
    print(f"第一层分类完成，处理了 {len(results)} 个文件。")
    return results


@app.post("/process_batch/serial", response_model=Layer2Response)
async def process_serial_batch(request: BatchRequest, http_request: Request):
    serial_model = MODELS.get('layer2_serial')
    if serial_model is None:
        raise HTTPException(status_code=500, detail="串行线波特率识别模型未加载")

    print(f"收到串行线批量处理请求，文件数: {len(request.iq_file_paths)}")
    try:
        # 【依赖】generate_serial_svg 函数，确保其在 serial_rec.py 中定义并已导入
        svg_filepath = generate_serial_svg(request.iq_file_paths, serial_model, OUTPUT_DIR)
        if svg_filepath is None:
            raise HTTPException(status_code=400, detail="处理失败，没有生成任何结果图。")

        svg_filename = os.path.basename(svg_filepath)
        base_url = str(http_request.base_url)
        svg_url = f"{base_url}{OUTPUT_DIR}/{svg_filename}"

        print(f"串行线处理完成，SVG可访问URL: {svg_url}")
        return Layer2Response(
            svg_url=svg_url,
            message=f"成功处理 {len(request.iq_file_paths)} 个串行线样本。"
        )
    except Exception as e:
        print(f"处理串行线样本时发生错误: {e}")
        raise HTTPException(status_code=500, detail=f"处理串行线样本失败: {str(e)}")


# 3. 添加 API 端点
# --- API 端点 (Endpoint) ---
# --- API 端点 (Endpoint) ---
@app.post("/api/feature_extraction/extract", tags=["可解释特征提取"], response_model=FeatureExtractionResponse)
def extract_features(request: FeatureExtractionRequest):
    try:
        model = FEATURE_MODELS.get(request.modelType)
        if model is None:
            raise HTTPException(status_code=400, detail=f"不支持或未成功加载的模型类型: {request.modelType}")

        result_data = process_feature_extraction(request.filePath, model)

        extraction_result = FeatureExtractionResult(
            input_signal=SignalData(data=result_data["input_signal"].tolist(), length=len(result_data["input_signal"])),
            extracted_feature=SignalData(data=result_data["extracted_feature"].tolist(), length=len(result_data["extracted_feature"])),
            original_signal=SignalData(data=result_data["original_signal"].tolist(), length=len(result_data["original_signal"])),
            metrics=MetricsComparison(
                before=MetricsData(**result_data["metrics"]["before"]),
                after=MetricsData(**result_data["metrics"]["after"])
            )
        )
        return FeatureExtractionResponse(
            message=f"{request.modelType}模型特征提取完成",
            modelType=request.modelType,
            result=extraction_result
        )
    except (FileNotFoundError, ValueError) as e:
        logger.warning(f"处理请求时发生已知错误: {str(e)}")
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"特征提取时发生未知错误: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"处理失败，发生内部错误: {str(e)}")

# --- 程序入口 ---
if __name__ == "__main__":
    TASK_MANAGER.clear()
    logger.info("服务器启动，任务管理器已清空。")
    uvicorn.run(app, host="0.0.0.0", port=5000)