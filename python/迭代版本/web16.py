# main.py
# 版本 7.0: 新增 Rigol 示波器采集接口
from collections import Counter
import torch.nn.functional as F
import uvicorn
# 【新方法】1. 导入base64库
import base64
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from typing import Dict, Any, List, Optional
import threading
import time
import datetime
import os

# --- 新增 Rigol 示波器相关导入 ---
try:
    import pyvisa
except ImportError:
    print("警告: pyvisa 未安装，Rigol 示波器功能将不可用。请运行 'pip install pyvisa pyvisa-py'。")
    pyvisa = None

os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
from pathlib import Path
import logging
import numpy as np
import torch
import pandas as pd

# --- 导入 cam_interface 中的 Grad-CAM 相关函数和Pydantic模型
from model.cam_interface import doSerialModel, doNetModel, doBfxModel, doVGAModel
import jieba
# --- 导入真实的设备API ---
# 确保 smdevice 包存在或已正确配置
try:
    from smdevice.sm_api import *
except ImportError:
    # 允许在没有实际设备API的情况下运行，但会警告
    print("警告: 无法导入 smdevice.sm_api。将使用模拟函数。")

# --- 导入AI模型处理模块 ---
try:
    from layer1_classifier import Model, predict_single_cable_type, normalized, CABLE_TYPE_MAPPING
    from serial_rec import SM, generate_serial_svg
    from Recognize_bfx import BM as BfxModel, generate_bfx_svg
    from Recognize_Network import NM as NetModel, generate_network_svg
    # from your_vga_model_module import VM as VGAModel, generate_vga_svg # 如果有VGA模型，也要从对应模块导入
except ImportError as e:
    print(f"错误：无法导入AI模型处理模块或模型类: {e}。部分功能可能受限。")


# --- [新功能] 导入 Neo4j 连接器 ---
try:
    from Neo4j import Neo4jConnector
except ImportError:
    print("严重错误: Neo4j.py 文件未找到，知识图谱功能将不可用。")
    Neo4jConnector = None
# --- 依赖的数据处理函数 ---
import numpy as np
import pandas as pd
import torch
from sklearn.metrics import mean_squared_error

# --- 修正后的 time2fft 函数（根据用户提供） ---
def time2fft(data_I: np.ndarray, data_Q: np.ndarray):
    """
    将IQ时域数据转换为频谱数据。
    """
    if len(data_I) != len(data_Q):
        min_len = min(len(data_I), len(data_Q))
        data_I = data_I[:min_len]
        data_Q = data_Q[:min_len]
    data_complex = data_I + 1j * data_Q
    data_fft = np.fft.fftshift(np.fft.fft(data_complex))
    max_abs_fft = np.max(np.abs(data_fft))
    if max_abs_fft == 0:
        mag = np.full_like(data_fft, -200.0)
    else:
        mag = 20 * np.log10(np.abs(data_fft) / max_abs_fft) - 60
    return np.round(mag, 2)


# --- 日志配置 ---
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler("../capture_service.log"), logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

# --- FastAPI 应用实例 ---
app = FastAPI(title="统一IQ信号智能分析服务", version="7.0")

# --- 静态文件目录配置 ---
OUTPUT_DIR = "../outputs"
os.makedirs(OUTPUT_DIR, exist_ok=True)
app.mount(f"/{OUTPUT_DIR}", StaticFiles(directory=OUTPUT_DIR), name="outputs")

# --- 全局状态管理 ---
TASK_MANAGER: Dict[str, Dict[str, Any]] = {}
GLOBAL_DEVICE_HANDLE: int = -1
RIGOL_DEVICE_INSTANCE: Optional[Any] = None  # 新增：用于存储 Rigol 示波器实例
MODELS: Dict[str, Any] = {}
FEATURE_MODELS: Dict[str, Any] = {}
# --- 全局状态与模型加载 ---
KG_driver: Optional[Neo4jConnector] = None


@app.on_event("startup")
def startup_event():
    """应用启动时连接数据库"""
    global KG_driver
    try:
        logger.info("正在加载并连接知识图谱...")
        # 重要: 请将这里的连接信息替换为你的实际数据库信息
        KG_driver = Neo4jConnector("bolt://localhost:7687", "neo4j", "123456")
        logger.info("知识图谱连接成功。")
    except Exception as e:
        logger.error(f"知识图谱加载时发生严重错误: {e}", exc_info=True)
        KG_driver = None

@app.on_event("shutdown")
def shutdown_event():
    """应用关闭时断开数据库连接"""
    if KG_driver:
        KG_driver.driver.close()
        logger.info("已断开与知识图谱数据库的连接。")



# --- 【修正点】新增中文介质到模型键的映射 ---
MEDIUM_TO_MODEL_KEY = {
    '串行通信线': 'serial',
    '网线': 'net',
    '被复线': 'bfx',
    'vga线': 'vga'
}

# --- 模型路径定义 ---
FE_MODEL_BASE_PATH = "../model/noise"
MODEL_PATHS_FE = {
    "serial": os.path.join(FE_MODEL_BASE_PATH, "SerialModel/model_epoch34.pth"),
    "net": os.path.join(FE_MODEL_BASE_PATH, "NetModel/model_epoch49.pth"),
    "bfx": os.path.join(FE_MODEL_BASE_PATH, "BfxModel/model_epoch47.pth"),
    "vga": os.path.join(FE_MODEL_BASE_PATH, "VGAModel/model_epoch25.pth"),
}
# --- 导入和加载AI模型 ---
try:
    logger.info("正在加载AI模型...")
    # ... (模型加载代码保持不变) ...
    # --- 第一层模型加载 ---
    layer1_model = Model(num_class=4)
    layer1_model.load_state_dict(torch.load("../model/813new4line.pt", map_location="cpu"))
    layer1_model.eval()
    MODELS['layer1_cable_type'] = layer1_model
    logger.info("第一层分类模型 (4linesSort.pt) 加载成功!")

    # --- 第二层模型加载 ---
    serial_model = SM()
    serial_model.load_state_dict(torch.load("../model/secondLayer/com/com_model8-3.pt", map_location="cpu"))
    serial_model.eval()
    MODELS['layer2_serial'] = serial_model
    logger.info("串行线模型 (SE_5fold.pt) 加载成功!")

    bfx_model = BfxModel()
    bfx_model.load_state_dict(torch.load("../model/secondLayer/bfx/bfx_model_155pv8-3.pt", map_location="cpu"))
    bfx_model.eval()
    MODELS['layer2_bfx'] = bfx_model
    logger.info("被复线模型 (BfxModel/SE_5fold_new.pt) 加载成功!")

    net_model = NetModel()
    net_model.load_state_dict(torch.load("../model/secondLayer/net/SE_5fold_new.pt", map_location="cpu"))
    net_model.eval()
    MODELS['layer2_network'] = net_model
    logger.info("网线模型 (NetModel/SE_5fold_new.pt) 加载成功!")

    # 加载特征提取（去噪）模型
    for model_name, model_path in MODEL_PATHS_FE.items():
        if os.path.exists(model_path):
            FEATURE_MODELS[model_name] = torch.load(model_path, map_location="cpu")
            FEATURE_MODELS[model_name].eval()
            logger.info(f"特征提取模型 '{model_name}' ({model_path}) 加载成功!")
        else:
            logger.error(f"特征提取模型文件未找到: {model_path}")

except Exception as e:
    logger.error(f"模型加载时发生严重错误: {e}", exc_info=True)
    if 'layer1_cable_type' not in MODELS:
        MODELS['layer1_cable_type'] = None

# ---------------------------------------------------------------------------
# Rigol 示波器控制类 (从 RigolConnect.py 集成)
# ---------------------------------------------------------------------------
if pyvisa:
    class RigolMSO8204:
        def __init__(self, ip='TCPIP0::192.168.1.10::INSTR', timeout=10000):
            self.ip = ip
            self.scope = None
            self.timeout = timeout
            self.rm = None
            self.sample_depth_map = {
                '1k': 1e3, '10k': 1e4, '100k': 1e5, '1M': 1e6,
                '10M': 1e7, '25M': 25e6, '50M': 5e7, '100M': 1e8, '125M': 125e6
            }

        def device_open(self):
            if self.scope is not None:
                logger.warning("设备已连接，无需重复连接。")
                return
            self.rm = pyvisa.ResourceManager()
            self.scope = self.rm.open_resource(self.ip)
            self.scope.timeout = self.timeout
            logger.info(f"成功连接到示波器: {self.ip}")

        def storage_wavefrom(self, channel, sample_depth, sample_rate):
            if self.scope is None:
                raise ConnectionError("示波器未连接，请先调用连接接口。")

            # 设置采集参数
            self.scope.write(":RUN")
            self.scope.write(":AUToscale")
            self.scope.write("*CLS")
            self.scope.write(":ACQ:TYPE NORMal")

            sample_depth_val = self.sample_depth_map.get(sample_depth)
            if sample_depth_val is None:
                raise ValueError(f"不支持的采集深度: {sample_depth}")

            scope_scale = sample_depth_val / sample_rate / 10
            self.scope.write(f":TIMebase:MAIN:SCALe {scope_scale}")
            self.scope.write(f":ACQuire:MDEPth {sample_depth}")
            self.scope.query("*OPC?")

            real_srate = float(self.scope.query(":ACQ:SRAT?"))
            if abs(real_srate - sample_rate) > sample_rate * 0.01:  # 允许1%的误差
                logger.warning(
                    f"实际采样率 {real_srate / 1e6:.2f}MHz 与目标采样率 {sample_rate / 1e6:.2f}MHz 不符。可能需要调整采集深度。")

            # 采集信号
            self.scope.write(":SING")
            self.scope.query("*OPC?")
            self.scope.write(":STOP")

            results = {}
            for ch in channel:
                if ch not in (1, 2, 3, 4):
                    raise ValueError("通道号必须是 1, 2, 3, 或 4。")
                self.scope.write(f":WAV:SOUR CHAN{ch}")
                self.scope.write(":WAV:MODE RAW")
                self.scope.write(":WAV:FORM WORD")
                self.scope.write(":WAV:BYTEOrder MSBF")

                data = self.scope.query_binary_values(":WAV:DATA?", datatype='H', container=np.array)

                # 换算真值
                # yref = float(self.scope.query(":WAV:YREF?"))
                # yinc = float(self.scope.query(":WAV:YINC?"))
                # yorg = float(self.scope.query(":WAV:YOR?"))
                # v_array = (data - yref - yorg) * yinc

                # 官方推荐的更准确的换算方法
                preamble = self.scope.query(':WAV:PRE?').split(',')
                yincrement = float(preamble[7])
                yorigin = float(preamble[8])
                yreference = float(preamble[9])
                v_array = (data - yreference) * yincrement + yorigin

                results[f'ch{ch}'] = v_array

            self.scope.write(":RUN")
            return results

        def device_close(self):
            if self.scope:
                self.scope.close()
                self.scope = None
            if self.rm:
                self.rm.close()
                self.rm = None
            logger.info("示波器连接已关闭。")


# ---------------------------------------------------------------------------
# Pydantic 模型定义
# ---------------------------------------------------------------------------
class BatchRequest(BaseModel):
    iq_file_paths: List[str]


class Layer1ResponseItem(BaseModel):
    file_path: str
    total_slices: int
    final_prediction: str
    type_counts: Dict[str, int]
    error: str = ""


# 【新方法】3. 修改响应模型，用 svg_content 替代 svg_url
class Layer2Response(BaseModel):
    svg_content: str
    message: str


# --- 【修正点】修正 FeatureExtractRequest 模型，使其能接收 scale_factor ---
class FeatureExtractRequest(BaseModel):
    file_path: str
    medium: str
    scale_factor: Optional[float] = None  # 设为可选，以保持向后兼容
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


class MediumFeatureResponse(BaseModel):
    status: str
    message: str
    file_path: str
    medium: str
    selected_features: List[str]
    feature_values: List[List[float]]


class SignalData(BaseModel):
    data: List[float]
    length: int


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


class GradCAMResult(BaseModel):
    input_signal: SignalData
    original_signal: SignalData
    cam_curve: SignalData


class GradCAMRequest(BaseModel):
    filePath: str
    modelType: str


class GradCAMResponse(BaseModel):
    status: str
    message: str
    modelType: str
    result: Optional[GradCAMResult] = None


# --- 新增：Rigol 示波器接口模型 ---
class RigolConnectRequest(BaseModel):
    ip: str = Field('TCPIP0::192.168.1.10::INSTR', description="示波器设备的VISA资源地址")


class RigolCaptureRequest(BaseModel):
    channel: List[int] = Field(..., description="采集通道列表，例如 [1] 或 [1, 2]")
    sample_depth: str = Field(...,
                              description="采集深度, 例如: '1k', '10k', '100k', '1M', '10M', '25M', '50M', '100M', '125M'")
    sample_rate: float = Field(..., description="采样率 (Hz), 例如: 250e6")
    filename: str = Field("rigol_waveform", description="保存波形数据的文件名 (不含扩展名)")


class RigolCaptureResponse(BaseModel):
    status: str
    message: str
    file_path: Optional[str] = None
    channels_captured: Optional[List[str]] = None


# --- 模型处理函数映射 (指向 cam_interface 中的     doXxxModel 函数) ---
MODEL_PROCESSORS = {
    "serial": doSerialModel,
    "net": doNetModel,
    "bfx": doBfxModel,
    "vga": doVGAModel
}


# ... (数据处理函数如 normalize, split 等保持不变) ...
def normalize(data):
    data = data.astype(np.float32)
    y = data - np.mean(data)
    max_val = np.max(np.abs(y))
    return y / max_val if max_val > 0 else y


def split(data, sample_length=10000):
    result_data = []
    num_segments = len(data) // sample_length
    for i in range(num_segments):
        start_idx = i * sample_length
        end_idx = (i + 1) * sample_length
        result_data.append(data[start_idx:end_idx])
    return np.array(result_data)


def concatenate(denoised_data):
    if len(denoised_data) == 0: return np.array([])
    return np.concatenate(denoised_data, axis=0).flatten()


def denoise_with_model(split_data, model: torch.nn.Module):
    denoised_data = []
    for segment in split_data:
        segment_tensor = torch.from_numpy(segment).unsqueeze(0).unsqueeze(0).to(torch.float32)
        with torch.no_grad():
            denoised_segment = model(segment_tensor)
        denoised_data.append(denoised_segment.cpu().numpy().squeeze())
    return denoised_data


def data_feature(data_time, win_size):
    win_num = len(data_time) // win_size
    feature_list = []
    for i in range(win_num):
        data = data_time[i * win_size: (i + 1) * win_size]
        s = pd.Series(data)
        df_mean = data.mean()
        df_var = data.var()
        df_skew = s.skew()
        df_kurt = s.kurt()
        df_std = data.std()
        df_rms = np.sqrt(pow(df_mean, 2) + pow(df_std, 2))
        df_RMSA = ((np.sqrt(abs(data))).mean()) ** 2
        df_arv = (abs(data)).mean()
        df_VPP = max(data) - min(data)
        df_Formfactor = df_rms / df_arv if df_arv != 0 else 0
        df_Peakfactor = max(data) / df_rms if df_rms != 0 else 0
        df_Clearancefactor = df_VPP / df_RMSA if df_RMSA != 0 else 0
        df_Impulsefactor = max(data) / df_arv if df_arv != 0 else 0
        feature_list.append([df_mean, df_var, df_skew, df_kurt, df_std, df_rms, df_RMSA, df_arv, df_VPP,
                             df_Formfactor, df_Peakfactor, df_Clearancefactor, df_Impulsefactor])
    return np.array(feature_list)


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


def downsample_data(data: np.ndarray, max_points: int = 2000) -> np.ndarray:
    if len(data) > max_points:
        logger.info(f"数据降采样：将 {len(data)} 个点降至 {max_points} 个点。")
        indices = np.linspace(0, len(data) - 1, max_points, dtype=int)
        return data[indices]
    return data


# --- Pydantic 模型定义 ---

# --- Pydantic 模型定义 ---
class CaptureParams(BaseModel):
    center_freq: float
    sample_rate: float
    bandwidth: float
    duration_s: float
    reference_level: float
    filename: str
    medium: str
    signal_type: str
    base_dir: str = "../iq_data"
    # 内部使用的字段
    decimation: Optional[int] = None
    device_sample_rate: Optional[float] = None
    scale_factor: Optional[float] = None


class FileMetadata(BaseModel):
    file_path: str
    file_size: int
    sample_count: int



def get_device_config_for_rate(target_rate: float) -> (int, int):
    """
    根据目标采样率计算 sm_api 需要的 base_rate_mode 和 decimation。
    这是修正后的核心转换逻辑。
    """
    target_rate_int = int(target_rate)

    # 假设 NATIVE 模式对应 200 MS/s (适用于 SM200C/SM435C)
    # 对于 SM200A/B, 这个值应为 50 MS/s 或 250 MS/s
    NATIVE_BASE_RATE = 200e6

    # 假设 LTE 模式对应 122.88 MS/s
    LTE_BASE_RATE = 122.88e6

    if target_rate_int == 30720000:  # 30.72 MS/s
        # 方案: 使用 LTE 模式
        decimation = int(round(LTE_BASE_RATE / target_rate))
        logger.info(f"匹配到 30.72 MS/s -> 使用 LTE 基础速率模式, 抽取值为 {decimation}")
        return SM_IQ_STREAM_SAMPLE_RATE_LTE, decimation
    else:
        # 方案: 其他所有速率都基于 NATIVE 模式计算
        decimation = int(round(NATIVE_BASE_RATE / target_rate))
        logger.info(f"匹配到 {target_rate / 1e6} MS/s -> 使用 NATIVE 基础速率模式, 抽取值为 {decimation}")
        return SM_IQ_STREAM_SAMPLE_RATE_NATIVE, decimation


def save_iq_data(iq_data: np.ndarray, params: CaptureParams):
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
        return {
            "file_path": str(file_path.absolute()),
            "file_size": file_size_bytes,
            "sample_count": sample_count,
            "scale_factor": params.scale_factor,
            "sample_rate": params.device_sample_rate,
        }
    except Exception as e:
        logger.error(f"保存IQ数据时出错: {e}")
        raise e



# --- 辅助函数 ---
def get_device_config_for_rate(target_rate: float) -> (int, int):
    """
    根据目标采样率计算 sm_api 需要的 base_rate_mode 和 decimation。
    这是修正后的核心转换逻辑。
    """
    target_rate_int = int(target_rate)

    # 假设 NATIVE 模式对应 200 MS/s (适用于 SM200C/SM435C)
    # 对于 SM200A/B, 这个值应为 50 MS/s 或 250 MS/s
    NATIVE_BASE_RATE = 200e6

    # 假设 LTE 模式对应 122.88 MS/s
    LTE_BASE_RATE = 122.88e6

    if target_rate_int == 30720000:  # 30.72 MS/s
        # 方案: 使用 LTE 模式
        decimation = int(round(LTE_BASE_RATE / target_rate))
        logger.info(f"匹配到 30.72 MS/s -> 使用 LTE 基础速率模式, 抽取值为 {decimation}")
        return SM_IQ_STREAM_SAMPLE_RATE_LTE, decimation
    else:
        # 方案: 其他所有速率都基于 NATIVE 模式计算
        decimation = int(round(NATIVE_BASE_RATE / target_rate))
        logger.info(f"匹配到 {target_rate / 1e6} MS/s -> 使用 NATIVE 基础速率模式, 抽取值为 {decimation}")
        return SM_IQ_STREAM_SAMPLE_RATE_NATIVE, decimation


def save_iq_slices(base_iq_data: np.ndarray, params: CaptureParams) -> List[FileMetadata]:
    SLICE_LENGTH = 500000
    num_slices = len(base_iq_data) // SLICE_LENGTH

    if num_slices == 0:
        logger.warning(f"采集到的总样本数({len(base_iq_data)})不足一个切片(500,000)，不保存任何文件。")
        return []

    metadata_list = []
    parent_dir_path = Path(params.base_dir) / f"{params.filename}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"
    parent_dir_path.mkdir(parents=True, exist_ok=True)

    logger.info(f"开始切片保存，总样本数: {len(base_iq_data)}，将生成 {num_slices} 个文件。")

    for i in range(num_slices):
        start_index = i * SLICE_LENGTH
        end_index = start_index + SLICE_LENGTH
        slice_data = base_iq_data[start_index:end_index]
        slice_filename = f"slice_{i:04d}.iq"
        file_path = parent_dir_path / slice_filename

        try:
            with open(file_path, 'wb') as f:
                slice_data.tofile(f)
            file_size_bytes = file_path.stat().st_size
            metadata_list.append(FileMetadata(
                file_path=str(file_path.absolute()),
                file_size=file_size_bytes,
                sample_count=len(slice_data)
            ))
        except Exception as e:
            logger.error(f"保存切片 {i} 到 {file_path} 时出错: {e}")
            continue

    logger.info(f"所有切片保存成功！共 {len(metadata_list)} 个文件。")
    return metadata_list


# --- 核心采集线程函数 ---
def capture_worker(task_id: str, params: CaptureParams):
    global TASK_MANAGER, GLOBAL_DEVICE_HANDLE
    stop_event = TASK_MANAGER[task_id]['stop_event']
    handle = GLOBAL_DEVICE_HANDLE

    try:
        if handle == -1:
            raise Exception("设备未连接或句柄无效。请先连接设备。")

        logger.info(f"[任务 {task_id}] 开始配置采集参数...")
        base_rate_mode, calculated_decimation = get_device_config_for_rate(params.sample_rate)
        params.decimation = calculated_decimation

        # 调用API前先检查状态
        status_result = sm_set_IQ_base_sample_rate(handle, base_rate_mode)
        if status_result.get('status', -1) != 0:
            raise Exception(f"设置基础采样率模式失败: {status_result}")

        status_result = sm_set_IQ_sample_rate(handle, params.decimation)
        if status_result.get('status', -1) != 0:
            raise Exception(f"设置抽取值失败: {status_result}")

        sm_set_IQ_center_freq(handle, params.center_freq)
        sm_set_IQ_bandwidth(handle, SM_TRUE, params.bandwidth)
        sm_set_ref_level(handle, params.reference_level)
        sm_configure(handle, SM_MODE_IQ_STREAMING)

        iq_params_status = sm_get_IQ_parameters(handle)
        device_actual_sample_rate = iq_params_status.get("sample_rate", 0.0)
        if device_actual_sample_rate <= 0:
            raise Exception("无法获取设备实际采样率，任务中止。")
        params.device_sample_rate = device_actual_sample_rate

        total_samples = int(params.duration_s * device_actual_sample_rate)
        logger.info(
            f"任务时长: {params.duration_s}s, 实际采样率: {device_actual_sample_rate / 1e6:.2f}MHz, 总计需采集 {total_samples} 个样本。")

        if total_samples < 500000:
            logger.warning(f"总样本数({total_samples})不足一个切片(500,000)，将不会生成任何文件。")

        iq_correction_status = sm_get_IQ_correction(handle)
        params.scale_factor = iq_correction_status.get("scale", 1.0)

        all_iq_data_chunks = []
        collected_samples = 0
        chunk_size = min(total_samples, 1000000)

        while collected_samples < total_samples:
            if stop_event.is_set():
                TASK_MANAGER[task_id].update({'status': 'stopped', 'message': '任务已被用户手动停止。'})
                return

            samples_to_capture = min(chunk_size, total_samples - collected_samples)
            if samples_to_capture <= 0: break

            result = sm_get_IQ(handle, samples_to_capture, 0, False)
            if result.get("status") != 0:
                raise Exception(f"获取IQ数据失败: {result.get('message')}")

            iq_chunk_corrected = result["iq_buf"] * params.scale_factor
            all_iq_data_chunks.append(iq_chunk_corrected)

            collected_samples += len(iq_chunk_corrected)
            progress = int((collected_samples / total_samples) * 100) if total_samples > 0 else 100
            TASK_MANAGER[task_id].update({'progress': progress, 'message': f"采集中... {progress}%"})

        all_files_metadata = []
        if all_iq_data_chunks:
            final_iq_data = np.concatenate(all_iq_data_chunks)
            all_files_metadata = save_iq_slices(final_iq_data, params)

        completion_data = {
            'status': 'completed',
            'progress': 100,
            'message': f'采集成功完成，共生成 {len(all_files_metadata)} 个切片文件。',
            'files': [meta.model_dump() for meta in all_files_metadata],
            'sample_rate': params.device_sample_rate,
            'scale_factor': params.scale_factor
        }
        TASK_MANAGER[task_id].update(completion_data)

    except Exception as e:
        error_msg = f"采集过程中发生错误: {e}"
        logger.error(f"[任务 {task_id}] {error_msg}", exc_info=True)
        TASK_MANAGER[task_id].update({'status': 'failed', 'message': error_msg})
    finally:
        logger.info(f"[任务 {task_id}] 采集线程已结束。")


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


# --- API Endpoints ---

@app.post("/api/device/connect", tags=["设备管理"])
def connect_device_api():
    logger.info("--- 设备连接接口 /api/device/connect 被成功调用了！ ---")
    global GLOBAL_DEVICE_HANDLE
    if GLOBAL_DEVICE_HANDLE != -1:
        logger.warning("设备已连接，无需重复连接。")
        return {"status": "success", "message": "设备已连接，句柄有效。"}

    try:
        logger.info("正在尝试以网络方式连接设备...")
        status_net = sm_open_networked_device(SM_ADDR_ANY, SM_DEFAULT_ADDR, SM_DEFAULT_PORT)

        if status_net.get("status") == 0:
            GLOBAL_DEVICE_HANDLE = status_net["device"]
            logger.info(f"网络设备连接成功，句柄: {GLOBAL_DEVICE_HANDLE}")
            return {"status": "success", "message": "网络设备连接成功。"}

        logger.warning(f"网络连接失败 (代码: {status_net.get('status')})，正在尝试以USB方式连接...")
        status_usb = sm_open_device()

        if status_usb.get("status") == 0:
            GLOBAL_DEVICE_HANDLE = status_usb["device"]
            logger.info(f"USB设备连接成功，句柄: {GLOBAL_DEVICE_HANDLE}")
            return {"status": "success", "message": "USB设备连接成功。"}

        error_msg = f"所有连接方式均失败。网络错误码: {status_net.get('status')}, USB错误码: {status_usb.get('status')}"
        logger.error(error_msg)
        raise HTTPException(status_code=500, detail=error_msg)

    except Exception as e:
        logger.error(f"设备连接过程中发生未知异常: {e}", exc_info=True)
        GLOBAL_DEVICE_HANDLE = -1
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(status_code=500, detail=f"设备连接时发生内部错误: {str(e)}")


@app.post("/api/device/disconnect", tags=["设备管理"])
def disconnect_device_api():
    global GLOBAL_DEVICE_HANDLE
    if GLOBAL_DEVICE_HANDLE == -1:
        return {"status": "success", "message": "设备未连接。"}
    try:
        sm_close_device(GLOBAL_DEVICE_HANDLE)
        logger.info(f"设备句柄 {GLOBAL_DEVICE_HANDLE} 已断开。")
        GLOBAL_DEVICE_HANDLE = -1
        return {"status": "success", "message": "设备断开成功。"}
    except Exception as e:
        logger.error(f"设备断开失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"设备断开失败: {e}")


# --- 新增：Rigol 示波器 API ---
@app.post("/api/rigol/connect", tags=["示波器采集"])
def connect_rigol_device(request: RigolConnectRequest):
    """连接到 Rigol 示波器"""
    global RIGOL_DEVICE_INSTANCE
    if RIGOL_DEVICE_INSTANCE is not None:
        return {"status": "warning", "message": "设备已连接，无需重复操作。"}
    if not pyvisa:
        raise HTTPException(status_code=500, detail="pyvisa库未安装，无法使用示波器功能。")
    try:
        device = RigolMSO8204(ip=request.ip)
        device.device_open()
        RIGOL_DEVICE_INSTANCE = device
        return {"status": "success", "message": f"成功连接到示波器: {request.ip}"}
    except Exception as e:
        logger.error(f"连接 Rigol 示波器失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"连接示波器失败: {str(e)}")


@app.post("/api/rigol/capture", tags=["示波器采集"], response_model=RigolCaptureResponse)
def capture_from_rigol(request: RigolCaptureRequest):
    """从 Rigol 示波器采集波形并保存为 CSV 文件"""
    global RIGOL_DEVICE_INSTANCE
    if RIGOL_DEVICE_INSTANCE is None:
        raise HTTPException(status_code=400, detail="示波器未连接，请先调用连接接口。")
    try:
        # 采集数据
        waveform_data = RIGOL_DEVICE_INSTANCE.storage_wavefrom(
            channel=request.channel,
            sample_depth=request.sample_depth,
            sample_rate=request.sample_rate
        )

        # 将数据转换为 DataFrame
        df = pd.DataFrame(waveform_data).T  # 转置使得每行是一个时间点，每列是一个通道
        df.columns = [f'ch{ch}' for ch in request.channel]

        # 保存为 CSV
        dir_path = Path(OUTPUT_DIR) / "rigol_captures"
        dir_path.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        file_path = dir_path / f"{request.filename}_{timestamp}.csv"

        df.to_csv(file_path, index=False)

        logger.info(f"示波器波形数据已保存至: {file_path}")

        return RigolCaptureResponse(
            status="success",
            message="波形采集并保存成功。",
            file_path=str(file_path.absolute()),
            channels_captured=list(waveform_data.keys())
        )
    except Exception as e:
        logger.error(f"从 Rigol 示波器采集数据失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"采集失败: {str(e)}")


@app.post("/api/rigol/disconnect", tags=["示波器采集"])
def disconnect_rigol_device():
    """断开与 Rigol 示波器的连接"""
    global RIGOL_DEVICE_INSTANCE
    if RIGOL_DEVICE_INSTANCE is None:
        return {"status": "success", "message": "设备本就未连接。"}
    try:
        RIGOL_DEVICE_INSTANCE.device_close()
        RIGOL_DEVICE_INSTANCE = None
        return {"status": "success", "message": "示波器断开成功。"}
    except Exception as e:
        logger.error(f"断开 Rigol 示波器连接失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"断开连接失败: {str(e)}")


@app.post("/api/capture/start", tags=["采集控制"], status_code=202)
def start_capture_task(params: CaptureParams):
    task_id = f"task_{datetime.datetime.now().strftime('%Y%m%d%H%M%S%f')}"
    TASK_MANAGER[task_id] = {
        'status': 'running', 'progress': 0, 'message': '任务已启动...',
        'stop_event': threading.Event(),
        'params': params.model_dump()  # 【修正】使用 .model_dump() 代替 .dict()
    }
    thread = threading.Thread(target=capture_worker, args=(task_id, params))
    thread.start()
    return {"status": "accepted", "message": "采集任务已启动", "task_id": task_id}


@app.get("/api/capture/status/{task_id}", tags=["采集控制"])
def get_task_status(task_id: str):
    task = TASK_MANAGER.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="未找到指定的任务ID")

    # 【核心修正】创建一个新的、可序列化的字典用于返回，而不是直接返回 task 对象
    response_data = {
        key: value
        for key, value in task.items()
        if not isinstance(value, threading.Event)  # 过滤掉不可序列化的 threading.Event
    }
    return response_data


# --- 13种特征提取接口 ---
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

        # 2. 读取IQ数据
        try:
            data = np.fromfile(file_path, dtype=np.float32)
            logger.info(f"成功读取文件: {file_path}, 数据长度: {len(data)}")
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"文件读取失败: {str(e)}")

        # 3. 提取时间序列数据（取偶数索引，参考calc_curve中的data_time = data[::2]）
        data_time = data[::2]  # 时间序列数据
        if len(data_time) == 0:
            raise HTTPException(status_code=400, detail="提取时间序列数据失败，数据长度为0")

#电力线就是VGA线
        # 4. 处理电力线介质的数据下采样（参考calc_curve）
        if request.medium == '电力线':
            data_time = data_time[:80000 * 12:12]  # 电力线特殊处理
            logger.info(f"电力线数据下采样后长度: {len(data_time)}")
        if request.medium == 'VGA线':
            data_time = data_time[:80000 * 12:12]  # VGA线特殊处理
            logger.info(f"VGA线数据下采样后长度: {len(data_time)}")


        # 5. 确定窗口大小（优先使用用户指定，否则按介质自动选择）
        medium = request.medium
        win_size = request.win_size
        if win_size is None:
            medium_win_map = {
                '被复线': 64,
                '网线': 200,
                '串行通信线': 512,
                '电力线': 400,
                'VGA线':400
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


@app.post("/api/feature/medium", tags=["特征提取"], response_model=MediumFeatureResponse)
def get_medium_features(request: FeatureExtractRequest):
    """
    根据介质类型筛选并返回特定的三个特征
    """
    try:
        # 此接口依赖于 /api/feature/extract，所以上面的修好后，这里也应该能正常工作
        feature_response = extract_features(request)

        medium_feature_map = {
            '被复线': ['峰峰值', '裕度因子', '标准差'],
            '网线': ['峰峰值', '波形因子', '峰值因子'],
            '串行通信线': ['标准差', '均方根', '整流平均值'],
            '电力线': ['方根幅值', '峭度', '波形因子'],
            'VGA线': ['方根幅值', '峭度', '波形因子']
        }

        if request.medium not in medium_feature_map:
            raise HTTPException(status_code=400, detail=f"不支持的介质类型: {request.medium}")

        selected_feature_names = medium_feature_map[request.medium]
        all_feature_names = [
            '均值', '方差', '偏度', '峭度', '标准差', '均方根', '方根幅值',
            '整流平均值', '峰峰值', '波形因子', '峰值因子', '裕度因子', '脉冲因子'
        ]

        feature_indices = [all_feature_names.index(name) for name in selected_feature_names]
        selected_features = [
            [window_features[i] for i in feature_indices]
            for window_features in feature_response.features
        ]

        return MediumFeatureResponse(
            status="success",
            message=f"成功筛选出 {request.medium} 的特征",
            file_path=feature_response.file_path,
            medium=feature_response.medium,
            selected_features=selected_feature_names,
            feature_values=selected_features
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"介质特征筛选失败: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"介质特征筛选失败: {str(e)}")


#---热力曲线接口---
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

#
# #---分类接口---
# @app.post("/predict/cable_type_batch", response_model=List[Layer1ResponseItem])
# async def predict_cable_type_batch(request: BatchRequest):
#     model = MODELS.get('layer1_cable_type')
#     if model is None:
#         raise HTTPException(status_code=500, detail="第一层分类模型未加载")
#
#     SLICE_LENGTH = 10000  # 切片长度固定为10000
#     results = []
#     ALL_CATEGORIES = ["串行线", "网线", "VGA线", "被复线", "其他类"]
#
#     for path in request.iq_file_paths:
#         try:
#             # 1. 读取并预处理数据
#             data = np.fromfile(path, dtype='float32')
#             data_I = data[0::2]  # 偶数索引为I
#             data_Q = data[1::2]  # 奇数索引为Q
#
#             # 确保数据长度足够
#             min_len = min(len(data_I), len(data_Q))
#             if min_len < SLICE_LENGTH:
#                 raise ValueError(f"文件长度不足，至少需要{SLICE_LENGTH * 2}个采样点")
#
#             # 归一化处理
#             data_I_norm = normalized(data_I)
#             data_Q_norm = normalized(data_Q)
#
#             # FFT变换
#             fft_data = time2fft(data_I_norm, data_Q_norm)
#
#             # 2. 计算可完整切分的数量（忽略不足部分）
#             total_slices = len(fft_data) // SLICE_LENGTH
#
#             # 3. 对每个切片进行预测并统计
#             type_counter = Counter()
#
#             for i in range(total_slices):
#                 start = i * SLICE_LENGTH
#                 end = start + SLICE_LENGTH
#                 slice_data = fft_data[start:end]
#
#                 # 转换为模型输入
#                 input_tensor = torch.from_numpy(slice_data).reshape(1, 1, -1).to(dtype=torch.float32)
#
#                 # 模型预测
#                 with torch.no_grad():
#                     prediction = model(input_tensor)
#                     probs = F.softmax(prediction, dim=1)
#
#                 # 获取预测类别
#                 pred_class_idx = probs.argmax(dim=1).item()
#                 pred_class_name = CABLE_TYPE_MAPPING.get(pred_class_idx, "其他类")
#
#                 # 更新计数器
#                 type_counter[pred_class_name] += 1
#
#             # 4. 构建结果
#
#             # 先获取CABLE_TYPE_MAPPING的原始顺序列表
#             sorted_types = list(CABLE_TYPE_MAPPING.values())
#
#             # 按原始顺序构建type_counts字典
#             type_counts = {cable_type: type_counter.get(cable_type, 0) for cable_type in sorted_types}
#
#             final_prediction = max(type_counts, key=type_counts.get) if type_counts else "其他类"
#
#             result = {
#                 "file_path": path,
#                 "total_slices": total_slices,
#                 "final_prediction": final_prediction,
#                 "type_counts": type_counts
#             }
#
#             results.append(result)
#
#         except Exception as e:
#             results.append({
#                 "file_path": path,
#                 "error": str(e),
#                 "total_slices": 0,
#                 "final_prediction": "分析失败",
#                 "type_counts": {}
#             })
#
#     return results

# from fastapi import FastAPI, HTTPException
# from typing import Dict, List
# import uuid
# import threading
# from datetime import datetime
# from pydantic import BaseModel
# import numpy as np
# import torch
# import torch.nn.functional as F
# from collections import Counter

# 导入必要的模块
# app = FastAPI()

# 任务状态存储
task_status: Dict[str, dict] = {}


# 请求模型定义
class BatchRequest(BaseModel):
    iq_file_paths: List[str]


class ProgressTracker:
    def __init__(self, task_id: str, total_files: int):
        self.task_id = task_id
        self.total_files = total_files
        self.current_file = 0
        self.current_slice = 0
        self.total_slices = 0
        self.status = "processing"
        self.message = "开始分析..."
        self.start_time = datetime.now()
        self.update_status()

    def update_status(self):
        progress = {
            "task_id": self.task_id,
            "percentage": self.calculate_percentage(),
            "current_file": self.current_file,
            "total_files": self.total_files,
            "current_slice": self.current_slice,
            "total_slices": self.total_slices,
            "status": self.status,
            "message": self.message,
            "elapsed_time": int((datetime.now() - self.start_time).total_seconds())
        }
        task_status[self.task_id] = progress

    def calculate_percentage(self):
        if self.total_files == 0:
            return 0
        file_progress = (self.current_file / self.total_files) * 100
        if self.total_slices > 0 and self.current_file < self.total_files:
            slice_progress = (self.current_slice / self.total_slices) * (100 / self.total_files)
            return min(99, int(file_progress + slice_progress))
        return int(file_progress)

    def set_file_progress(self, file_index: int, message: str = None):
        self.current_file = file_index
        self.current_slice = 0
        self.total_slices = 0
        if message:
            self.message = message
        self.update_status()

    def set_slice_progress(self, slice_index: int, total_slices: int, message: str = None):
        self.current_slice = slice_index
        self.total_slices = total_slices
        if message:
            self.message = message
        self.update_status()

    def set_completed(self, message: str = "分析完成"):
        self.status = "completed"
        self.message = message
        self.current_file = self.total_files
        self.percentage = 100
        self.update_status()

    def set_error(self, message: str):
        self.status = "error"
        self.message = message
        self.update_status()


@app.get("/progress/{task_id}")
async def get_progress(task_id: str):
    """查询任务进度"""
    if task_id not in task_status:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task_status[task_id]


# @app.post("/predict/cable_type_batch")
# async def predict_cable_type_batch(request: BatchRequest):
#     """启动批量预测任务"""
#     # 生成唯一任务ID
#     task_id = str(uuid.uuid4())
#
#     # 在后台线程中处理任务
#     def process_task():
#         try:
#             _process_batch_prediction(task_id, request)
#         except Exception as e:
#             # 确保task_id存在于task_status中
#             if task_id in task_status:
#                 task_status[task_id]["status"] = "error"
#                 task_status[task_id]["message"] = f"处理失败: {str(e)}"
#             else:
#                 # 如果不存在，创建一个错误状态
#                 task_status[task_id] = {
#                     "task_id": task_id,
#                     "status": "error",
#                     "message": f"处理失败: {str(e)}",
#                     "percentage": 0,
#                     "elapsed_time": 0
#                 }
#
#     # 启动后台线程
#     thread = threading.Thread(target=process_task)
#     thread.daemon = True
#     thread.start()
#
#     # 立即返回任务ID
#     return {
#         "task_id": task_id,
#         "status": "started",
#         "message": "任务已开始，请使用task_id查询进度"
#     }


#--- 【修复】恢复同步的第一层分类接口 ---
@app.post("/predict/cable_type_batch", response_model=List[Layer1ResponseItem])
async def predict_cable_type_batch(request: BatchRequest):
    """
    对IQ样本进行第一层分类（线缆类型），同步返回结果。
    """
    model = MODELS.get('layer1_cable_type')
    if model is None:
        raise HTTPException(status_code=500, detail="第一层分类模型未加载")

    SLICE_LENGTH = 10000  # 切片长度固定为10000
    results = []

    for path in request.iq_file_paths:
        try:
            # 1. 读取并预处理数据
            data = np.fromfile(path, dtype='float32')
            data_I = data[0::2]  # 偶数索引为I
            data_Q = data[1::2]  # 奇数索引为Q

            # 确保数据长度足够
            min_len = min(len(data_I), len(data_Q))
            if min_len < SLICE_LENGTH:
                raise ValueError(f"文件长度不足，至少需要{SLICE_LENGTH * 2}个采样点")

            # 归一化处理
            data_I_norm = normalized(data_I)
            data_Q_norm = normalized(data_Q)

            # FFT变换
            fft_data = time2fft(data_I_norm, data_Q_norm)

            # 2. 计算可完整切分的数量（忽略不足部分）
            total_slices = len(fft_data) // SLICE_LENGTH
            if total_slices == 0:
                raise ValueError(f"数据量不足以生成一个切片（需要 {SLICE_LENGTH} 点，实际 {len(fft_data)} 点）")

            # 3. 对每个切片进行预测并统计
            type_counter = Counter()

            for i in range(total_slices):
                start = i * SLICE_LENGTH
                end = start + SLICE_LENGTH
                slice_data = fft_data[start:end]

                # 转换为模型输入
                input_tensor = torch.from_numpy(slice_data).reshape(1, 1, -1).to(dtype=torch.float32)

                # 模型预测
                with torch.no_grad():
                    prediction = model(input_tensor)
                    probs = F.softmax(prediction, dim=1)

                # 获取预测类别
                pred_class_idx = probs.argmax(dim=1).item()
                pred_class_name = CABLE_TYPE_MAPPING.get(pred_class_idx, "其他类")

                # 更新计数器
                type_counter[pred_class_name] += 1

            # 4. 构建结果

            # 先获取CABLE_TYPE_MAPPING的原始顺序列表
            sorted_types = list(CABLE_TYPE_MAPPING.values())

            # 按原始顺序构建type_counts字典
            type_counts = {cable_type: type_counter.get(cable_type, 0) for cable_type in sorted_types}

            # final_prediction = max(type_counts, key=type_counts.get) if type_counts else "其他类"
            final_prediction = max(type_counts, key=type_counts.get) if type_counts else "其他类"

            result = {
                "file_path": path,
                "total_slices": total_slices,
                "final_prediction": final_prediction,
                "type_counts": type_counts
            }
            results.append(result)

        except Exception as e:
            logger.error(f"处理文件 {path} 时发生错误: {e}", exc_info=True)
            results.append({
                "file_path": path,
                "error": str(e),
                "total_slices": 0,
                "final_prediction": "分析失败",
                "type_counts": {}
            })

    return results

@app.get("/results/{task_id}")
async def get_results(task_id: str):
    """获取任务结果"""
    if task_id not in task_status:
        raise HTTPException(status_code=404, detail="任务不存在")

    task_info = task_status[task_id]
    if task_info["status"] != "completed":
        if task_info["status"] == "error":
            raise HTTPException(status_code=400, detail=f"任务失败: {task_info.get('message', '未知错误')}")
        else:
            raise HTTPException(status_code=400, detail="任务尚未完成")

    return task_info.get("results", [])


def _process_batch_prediction(task_id: str, request: BatchRequest):
    """实际的批量预测处理函数"""
    model = MODELS.get('layer1_cable_type')  # 假设MODELS是全局变量
    if model is None:
        task_status[task_id] = {
            "task_id": task_id,
            "status": "error",
            "message": "第一层分类模型未加载",
            "percentage": 0,
            "elapsed_time": 0
        }
        return

    SLICE_LENGTH = 10000
    results = []
    total_files = len(request.iq_file_paths)

    # 初始化进度跟踪器
    progress = ProgressTracker(task_id, total_files)

    for file_index, path in enumerate(request.iq_file_paths):
        try:
            progress.set_file_progress(
                file_index + 1,
                f"正在处理文件 {file_index + 1}/{total_files}: {path.split('/')[-1]}"
            )

            # 1. 读取并预处理数据
            data = np.fromfile(path, dtype='float32')
            data_I = data[0::2]
            data_Q = data[1::2]

            min_len = min(len(data_I), len(data_Q))
            if min_len < SLICE_LENGTH:
                raise ValueError(f"文件长度不足，至少需要{SLICE_LENGTH * 2}个采样点")

            # 归一化处理 (假设normalized函数已定义)
            data_I_norm = normalized(data_I)
            data_Q_norm = normalized(data_Q)

            # FFT变换 (假设time2fft函数已定义)
            fft_data = time2fft(data_I_norm, data_Q_norm)

            # 2. 计算切片数量
            total_slices = len(fft_data) // SLICE_LENGTH
            type_counter = Counter()

            # 3. 处理每个切片
            for i in range(total_slices):
                start = i * SLICE_LENGTH
                end = start + SLICE_LENGTH
                slice_data = fft_data[start:end]

                input_tensor = torch.from_numpy(slice_data).reshape(1, 1, -1).to(dtype=torch.float32)

                with torch.no_grad():
                    prediction = model(input_tensor)
                    probs = F.softmax(prediction, dim=1)

                pred_class_idx = probs.argmax(dim=1).item()
                pred_class_name = CABLE_TYPE_MAPPING.get(pred_class_idx, "其他类")  # 假设CABLE_TYPE_MAPPING已定义
                type_counter[pred_class_name] += 1

                # 每处理20个切片更新一次进度
                if i % 20 == 0:
                    progress.set_slice_progress(
                        i + 1,
                        total_slices,
                        f"处理文件 {file_index + 1}/{total_files}, 切片 {i + 1}/{total_slices}"
                    )

            # 构建结果
            sorted_types = list(CABLE_TYPE_MAPPING.values())
            type_counts = {cable_type: type_counter.get(cable_type, 0) for cable_type in sorted_types}
            final_prediction = max(type_counts, key=type_counts.get) if type_counts else "其他类"

            result = {
                "file_path": path,
                "total_slices": total_slices,
                "final_prediction": final_prediction,
                "type_counts": type_counts
            }
            results.append(result)

        except Exception as e:
            progress.set_error(f"文件 {file_index + 1} 处理失败: {str(e)}")
            results.append({
                "file_path": path,
                "error": str(e),
                "total_slices": 0,
                "final_prediction": "分析失败",
                "type_counts": {}
            })
            # 继续处理下一个文件而不是整体失败
            continue

    # 完成处理
    progress.set_completed(f"所有文件处理完成，共处理 {total_files} 个文件")

    # 将结果存储到任务状态中
    task_status[task_id]["results"] = results


# 清理过期任务的定时任务（可选）
import asyncio


async def cleanup_old_tasks():
    """清理超过1小时的旧任务"""
    while True:
        current_time = datetime.now()
        expired_tasks = []

        for task_id, task_info in task_status.items():
            if "start_time" in task_info:
                task_start = datetime.fromisoformat(task_info["start_time"])
                if (current_time - task_start).total_seconds() > 3600:  # 1小时
                    expired_tasks.append(task_id)

        for task_id in expired_tasks:
            del task_status[task_id]

        await asyncio.sleep(300)  # 每5分钟检查一次


# 启动清理任务
@app.on_event("startup")
async def startup_event():
    asyncio.create_task(cleanup_old_tasks())

@app.post("/process_batch/serial", response_model=Layer2Response)
async def process_serial_batch(request: BatchRequest):  # 不再需要 http_request
    serial_model = MODELS.get('layer2_serial')
    if serial_model is None:
        raise HTTPException(status_code=500, detail="串行线波特率识别模型未加载")

    print(f"收到串行线批量处理请求，文件数: {len(request.iq_file_paths)}")
    try:
        # 依赖 generate_serial_svg 函数，它返回生成的SVG文件路径
        svg_filepath = generate_serial_svg(request.iq_file_paths, serial_model, OUTPUT_DIR)
        if svg_filepath is None:
            raise HTTPException(status_code=400, detail="处理失败，没有生成任何结果图。")

        # 读取SVG文件内容
        with open(svg_filepath, "rb") as f:
            svg_bytes = f.read()

        # 将SVG内容编码为Base64字符串
        svg_base64_content = base64.b64encode(svg_bytes).decode("utf-8")

        print(f"串行线处理完成，SVG已编码为Base64。")

        # 返回包含Base64内容的响应
        return Layer2Response(
            svg_content=svg_base64_content,
            message=f"成功处理 {len(request.iq_file_paths)} 个串行线样本。"
        )
    except Exception as e:
        print(f"处理串行线样本时发生错误: {e}")
        raise HTTPException(status_code=500, detail=f"处理串行线样本失败: {str(e)}")


@app.post("/process_batch/network", response_model=Layer2Response)
async def process_network_batch(request: BatchRequest):
    network_model = MODELS.get('layer2_network')
    if network_model is None:
        raise HTTPException(status_code=500, detail="网线协议识别模型未加载")

    print(f"收到网线批量处理请求，文件数: {len(request.iq_file_paths)}")
    try:
        # 依赖 generate_network_svg 函数
        svg_filepath = generate_network_svg(request.iq_file_paths, network_model, OUTPUT_DIR)
        if svg_filepath is None:
            raise HTTPException(status_code=400, detail="处理失败，没有生成任何结果图。")

        # 读取SVG文件内容
        with open(svg_filepath, "rb") as f:
            svg_bytes = f.read()

        # 将SVG内容编码为Base64字符串
        svg_base64_content = base64.b64encode(svg_bytes).decode("utf-8")

        print(f"网线处理完成，SVG已编码为Base64。")

        return Layer2Response(
            svg_content=svg_base64_content,
            message=f"成功处理 {len(request.iq_file_paths)} 个网线样本。"
        )
    except Exception as e:
        print(f"处理网线样本时发生错误: {e}")
        raise HTTPException(status_code=500, detail=f"处理网线样本失败: {str(e)}")


@app.post("/process_batch/bfx", response_model=Layer2Response)
async def process_bfx_batch(request: BatchRequest):
    bfx_model = MODELS.get('layer2_bfx')
    if bfx_model is None:
        raise HTTPException(status_code=500, detail="被复线识别模型未加载")

    print(f"收到被复线批量处理请求，文件数: {len(request.iq_file_paths)}")
    try:
        # 依赖 generate_bfx_svg 函数
        svg_filepath = generate_bfx_svg(request.iq_file_paths, bfx_model, OUTPUT_DIR)
        if svg_filepath is None:
            raise HTTPException(status_code=400, detail="处理失败，没有生成任何结果图。")

        # 读取SVG文件内容
        with open(svg_filepath, "rb") as f:
            svg_bytes = f.read()

        # 将SVG内容编码为Base64字符串
        svg_base64_content = base64.b64encode(svg_bytes).decode("utf-8")

        print(f"被复线处理完成，SVG已编码为Base64。")

        return Layer2Response(
            svg_content=svg_base64_content,
            message=f"成功处理 {len(request.iq_file_paths)} 个被复线样本。"
        )
    except Exception as e:
        print(f"处理被复线样本时发生错误: {e}")
        raise HTTPException(status_code=500, detail=f"处理被复线样本失败: {str(e)}")


@app.post("/predict/vga", response_model=Layer2Response)
async def process_vga_batch(request: BatchRequest):
    # VGA模型暂未实现，返回占位响应
    print(f"收到VGA批量处理请求，文件数: {len(request.iq_file_paths)}")

    # 生成一个简单的占位SVG
    placeholder_svg = """
    <svg width="400" height="300" xmlns="http://www.w3.org/2000/svg">
        <rect width="100%" height="100%" fill="#f0f0f0"/>
        <text x="200" y="150" text-anchor="middle" font-family="Arial" font-size="16" fill="#666">
            VGA信号分析功能
        </text>
        <text x="200" y="180" text-anchor="middle" font-family="Arial" font-size="14" fill="#666">
            即将推出，敬请期待
        </text>
    </svg>
    """

    svg_base64_content = base64.b64encode(placeholder_svg.encode("utf-8")).decode("utf-8")

    return Layer2Response(
        svg_content=svg_base64_content,
        message=f"VGA分析功能开发中，已处理 {len(request.iq_file_paths)} 个样本的占位响应。"
    )

#---去噪接口--
@app.post("/api/feature_extraction/extract", tags=["可解释特征提取"], response_model=FeatureExtractionResponse)
def feature_extraction(request: FeatureExtractionRequest):
    try:
        model = FEATURE_MODELS.get(request.modelType)
        if model is None:
            raise HTTPException(status_code=400, detail=f"不支持或未成功加载的模型类型: {request.modelType}")

        result_data = process_feature_extraction(request.filePath, model)

        extraction_result = FeatureExtractionResult(
            input_signal=SignalData(data=result_data["input_signal"].tolist(), length=len(result_data["input_signal"])),
            extracted_feature=SignalData(data=result_data["extracted_feature"].tolist(),
                                         length=len(result_data["extracted_feature"])),
            original_signal=SignalData(data=result_data["original_signal"].tolist(),
                                       length=len(result_data["original_signal"])),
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

# --- [新功能] FastAPI 启动和关闭事件 ---


# ---------------------------------------------------------------------------
# [新功能] 知识图谱 API 模型
# ---------------------------------------------------------------------------


# --- Pydantic 数据模型 ---
class KGRequest(BaseModel):
    source_name: str

class KGAnswer(BaseModel):
    explain: str

class KGSourceList(BaseModel):
    sources: List[str]

# ---------------------------------------------------------------------------
# [新功能] 知识图谱 API 接口
# ---------------------------------------------------------------------------
# --- API Endpoints ---
@app.get("/kg/sources", response_model=KGSourceList, tags=["知识图谱接口"])
async def get_sources():
    """
    (新增) 获取所有可用的泄漏源列表，用于前端下拉框。
    """
    if not KG_driver:
        raise HTTPException(status_code=503, detail="知识图谱服务不可用")
    try:
        sources = KG_driver.get_all_leakage_sources()
        return KGSourceList(sources=sources)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取泄漏源列表失败: {str(e)}")


@app.post("/kg/file_KGAnalyze", response_model=KGAnswer, tags=["知识图谱接口"])
async def file_KGanalyze(request: KGRequest):
    """
    通过数据库中信号的泄漏源类型，对信号进行分析。
    """
    if not KG_driver:
        raise HTTPException(status_code=503, detail="知识图谱服务不可用")
    try:
        # 根据 Word 文档，此接口只做信号分析
        result = KG_driver.KGAnalyze(request.source_name)
        # 如果需要附加解释，可以取消下面这行注释
        # result += '\n' + KG_driver.find_explain(request.source_name)
        return KGAnswer(explain=result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"使用知识图谱分析信号失败: {str(e)}")


@app.post("/kg/text_KGAnalyze", response_model=KGAnswer, tags=["知识图谱接口"])
async def text_KGanalyze(request: KGRequest):
    """
    输入文本，使用知识图谱进行分析，回答领域问题。
    """
    if not KG_driver:
        raise HTTPException(status_code=503, detail="知识图谱服务不可用")
    try:
        if not request.source_name:
            raise HTTPException(status_code=400, detail=f"请输入文本！")

        words = jieba.lcut(request.source_name)
        unique_words = set(words)
        matched_words = [word for word in unique_words if word in KG_driver.dict_set]

        if matched_words:
            result_parts = []
            for name in matched_words:
                # KGAnalyze2 用于生成更适合问答的句子
                analysis = KG_driver.KGAnalyze2(name)
                explanation = KG_driver.find_explain(name)
                result_parts.append(f"{analysis}\n{explanation}")

            final_result = "\n----------------------------------------------------\n".join(result_parts)
            return KGAnswer(explain=final_result)

        return KGAnswer(explain="抱歉，知识图谱中暂未更新此内容")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"使用知识图谱分析文本失败: {str(e)}")



# --- 程序入口 ---
if __name__ == "__main__":
    TASK_MANAGER.clear()
    logger.info("服务器启动，任务管理器已清空。")
    uvicorn.run(app, host="0.0.0.0", port=5000)
