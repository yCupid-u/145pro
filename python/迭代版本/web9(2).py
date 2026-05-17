# main.py
# 版本 6.0: 移除数据库操作，将元数据通过API返回给Java端处理
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Dict, Any, List
import threading
import datetime
import os
from pathlib import Path
import logging
import numpy as np
import torch

# --- 导入真实的设备API ---
try:
    from smdevice.sm_api import *
except ImportError:
    # 如果 smdevice 包不存在，则从当前目录导入 sm_api (用于本地测试)
    from sm_api import *

# --- 日志配置 ---
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler("../iq_process/capture_service.log"), logging.StreamHandler()]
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
MODELS: Dict[str, Any] = {}

# --- 导入和加载AI模型 ---
# (省略，与之前版本相同)

# ---------------------------------------------------------------------------
# 1. 分步导入模块，提供更精确的错误提示
# ---------------------------------------------------------------------------
try:
    # 导入第二层（串行线）模型和处理函数
    from 中.serial_rec import SM, generate_serial_svg

    print("成功导入 'serial_rec.py'")
except ImportError:
    print("错误：无法导入 'serial_rec.py'。请确保它和 main.py 在同一个文件夹中。")
    exit()

try:
    # 导入第一层（线缆类型）模型和处理函数
    from layer1_classifier import CableTypeClassifier, predict_single_cable_type

    print("成功导入 'layer1_classifier.py'")
except ImportError:
    print("错误：无法导入 'layer1_classifier.py'。请确保您已经创建了这个文件。")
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


# ---------------------------------------------------------------------------
# 3. 初始化FastAPI应用并加载所有模型
# ---------------------------------------------------------------------------

models = {}
try:
    # 加载真实的第一层分类模型
    print("正在加载第一层分类模型 (4linesSort.pt)...")
    # 根据您的 show_shape.py，模型有5个输出类别
    layer1_model = CableTypeClassifier(num_classes=5)
    layer1_model.load_state_dict(torch.load("../model/4linesSort.pt", map_location="cpu"))
    layer1_model.eval()
    models['layer1_cable_type'] = layer1_model
    print("第一层分类模型加载成功!")

    # 加载第二层分类模型 (串行线波特率识别)
    print("正在加载串行线波特率识别模型 (SE_5fold.pt)...")
    serial_model = SM()
    serial_model.load_state_dict(torch.load("../model/secondLayer/com/SE_5fold.pt", map_location="cpu"))
    serial_model.eval()
    models['layer2_serial'] = serial_model
    print("串行线模型加载成功!")

    # TODO: 在此加载其他第二层模型...

except Exception as e:
    print(f"模型加载时发生严重错误: {e}")


# --- Pydantic 数据模型 ---
class CaptureParams(BaseModel):
    center_freq: float = 350e3
    decimation: int = 1
    bandwidth: float = 500e3
    samples_per_capture: int = 3125000
    reference_level: float = -20
    filename: str = "capture"
    signal_type: str = "串行线"  # 修正了原参数名 signal -> signal_type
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


@app.post("/api/capture/stop/{task_id}", tags=["采集控制"])
def stop_capture_task(task_id: str):
    task = TASK_MANAGER.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="未找到指定的任务ID")
    if task['status'] != 'running':
        return {"status": "ignored", "message": f"任务当前状态为 {task['status']}，无法停止。"}
    task['stop_event'].set()
    return {"status": "accepted", "message": "停止指令已发送，任务将尽快中止。"}


# --- AI模型推理接口 (保持不变) ---
@app.post("/predict/cable_type_batch", response_model=List[Layer1ResponseItem])
async def predict_cable_type_batch(request: BatchRequest):
    model = models.get('layer1_cable_type')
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
    serial_model = models.get('layer2_serial')
    if serial_model is None:
        raise HTTPException(status_code=500, detail="串行线波特率识别模型未加载")

    print(f"收到串行线批量处理请求，文件数: {len(request.iq_file_paths)}")
    try:
        svg_filepath = generate_serial_svg(request.iq_file_paths, serial_model, OUTPUT_DIR)
        if svg_filepath is None:
            raise HTTPException(status_code=400, detail="处理失败，没有生成任何结果图。")

        svg_filename = os.path.basename(svg_filepath)
        base_url = str(http_request.base_url)
        svg_url = f"{base_url}outputs/{svg_filename}"

        print(f"串行线处理完成，SVG可访问URL: {svg_url}")
        return Layer2Response(
            svg_url=svg_url,
            message=f"成功处理 {len(request.iq_file_paths)} 个串行线样本。"
        )
    except Exception as e:
        print(f"处理串行线样本时发生错误: {e}")
        raise HTTPException(status_code=500, detail=f"处理串行线样本失败: {str(e)}")


# --- 程序入口 ---
if __name__ == "__main__":
    TASK_MANAGER.clear()
    logger.info("服务器启动，任务管理器已清空。")
    uvicorn.run(app, host="0.0.0.0", port=5000)
