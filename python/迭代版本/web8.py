# main_refactored.py
# 功能: 一个健壮的、支持任务管理和AI模型推理的统一采集服务 (已集成真实SDK)
import uvicorn
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Dict, Any, List
import threading
import datetime
import os
from pathlib import Path
import logging
import numpy as np
import mysql.connector
from mysql.connector import Error
import asyncio
import torch

# --- 导入真实的设备API ---
from sm_api import *

# --- 日志配置 ---
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler("../iq_process/capture_service.log"), logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

# --- FastAPI 应用实例 ---
app = FastAPI(title="统一IQ信号智能分析服务", version="3.0")

# --- 静态文件目录配置 (用于提供模型分析结果) ---
OUTPUT_DIR = "../outputs"
os.makedirs(OUTPUT_DIR, exist_ok=True)
app.mount(f"/{OUTPUT_DIR}", StaticFiles(directory=OUTPUT_DIR), name="outputs")

# --- 数据库配置 ---
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '',  # 请填入您的数据库密码
    'database': 'iqcatch',
    'raise_on_warnings': True
}

# --- 全局状态管理 ---
DEVICE_HANDLE = None
TASK_MANAGER: Dict[str, Dict[str, Any]] = {}
MODELS: Dict[str, Any] = {}

# --- 导入模型处理模块 (提供精确错误提示) ---
try:
    from 中.serial_rec import SM, generate_serial_svg

    logger.info("成功导入 'serial_rec.py'")
except ImportError:
    logger.error("错误：无法导入 'serial_rec.py'。请确保它和主程序在同一个文件夹中。")
    SM, generate_serial_svg = None, None

try:
    from layer1_classifier import CableTypeClassifier, predict_single_cable_type

    logger.info("成功导入 'layer1_classifier.py'")
except ImportError:
    logger.error("错误：无法导入 'layer1_classifier.py'。请确保您已经创建了这个文件。")
    CableTypeClassifier, predict_single_cable_type = None, None

# --- 加载所有AI模型 ---
try:
    if CableTypeClassifier:
        logger.info("正在加载第一层分类模型 (4linesSort.pt)...")
        layer1_model = CableTypeClassifier(num_classes=5)
        layer1_model.load_state_dict(torch.load("../model/4linesSort.pt", map_location="cpu"))
        layer1_model.eval()
        MODELS['layer1_cable_type'] = layer1_model
        logger.info("第一层分类模型加载成功!")

    if SM:
        logger.info("正在加载串行线波特率识别模型 (SE_5fold.pt)...")
        serial_model = SM()
        serial_model.load_state_dict(torch.load("../model/secondLayer/com/SE_5fold.pt", map_location="cpu"))
        serial_model.eval()
        MODELS['layer2_serial'] = serial_model
        logger.info("串行线模型加载成功!")

except Exception as e:
    logger.error(f"模型加载时发生严重错误: {e}")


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


class BatchRequest(BaseModel):
    iq_file_paths: List[str]


class Layer1ResponseItem(BaseModel):
    file_path: str
    cable_type: str
    confidence: float


class Layer2Response(BaseModel):
    svg_url: str
    message: str


# --- 数据库与文件操作 (与上一版相同，保持折叠) ---
def create_database_connection():
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        if connection.is_connected():
            return connection
    except Error as e:
        logger.error(f"数据库连接错误: {e}")
        return None


def insert_iq_data(file_path: str, params: CaptureParams, file_size_bytes: int, sample_count: int):
    connection = create_database_connection()
    if not connection: return
    cursor = connection.cursor()
    try:
        query = """
        INSERT INTO iq_data (filename, file_path, file_size_bytes, sample_count, center_freq, decimation, reference_level, bandwidth, signal_type, timestamp)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
        """
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        values = (params.filename, str(file_path), file_size_bytes, sample_count, params.center_freq, params.decimation,
                  params.reference_level, params.bandwidth, params.signal_type, timestamp)
        cursor.execute(query, values)
        connection.commit()
        logger.info(f"已成功将元数据插入数据库: {params.filename}")
    except Error as e:
        logger.error(f"插入IQ数据时出错: {e}")
    finally:
        if connection and connection.is_connected():
            cursor.close()
            connection.close()


def save_iq_data(iq_data: np.ndarray, params: CaptureParams):
    dir_path = Path(
        params.base_dir) / f"sm200c_iq_{params.filename}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"
    dir_path.mkdir(parents=True, exist_ok=True)

    filename = f"iq_capture_{params.filename}.iq"
    file_path = dir_path / filename
    try:
        with open(file_path, 'wb') as f:
            iq_data.tofile(f)
        file_size_bytes = file_path.stat().st_size
        sample_count = len(iq_data)
        logger.info(f"IQ 数据保存成功! 路径: {file_path}, 大小: {file_size_bytes / (1024 * 1024):.2f} MB")
        insert_iq_data(file_path, params, file_size_bytes, sample_count)
    except Exception as e:
        logger.error(f"保存IQ数据时出错: {e}")
        raise e


# --- 核心采集线程函数 (与上一版相同，保持折叠) ---
def capture_worker(task_id: str, params: CaptureParams):
    global TASK_MANAGER
    stop_event = TASK_MANAGER[task_id]['stop_event']
    logger.info(f"[任务 {task_id}] 采集线程已启动。")

    try:
        if not DEVICE_HANDLE:
            raise Exception("设备未连接，无法开始采集。")

        # 1. 设备配置 (使用真实SDK)
        sm_set_IQ_center_freq(DEVICE_HANDLE, params.center_freq)
        sm_set_IQ_sample_rate(DEVICE_HANDLE, params.decimation)
        sm_set_IQ_bandwidth(DEVICE_HANDLE, SM_TRUE, params.bandwidth)
        sm_set_ref_level(DEVICE_HANDLE, params.reference_level)
        sm_configure(DEVICE_HANDLE, SM_MODE_IQ)
        logger.info(f"[任务 {task_id}] 设备配置完成。")

        # 2. 分块采集以汇报进度
        total_samples = params.samples_per_capture
        chunk_size = total_samples // 10 if total_samples > 10 else total_samples
        all_iq_data_chunks = []

        for i in range(10):
            if stop_event.is_set():
                TASK_MANAGER[task_id].update({'status': 'stopped', 'message': '任务已被用户手动停止。'})
                logger.info(f"[任务 {task_id}] 检测到停止信号，正在中止...")
                return

            status = sm_get_IQ(DEVICE_HANDLE, chunk_size, SM_FALSE, SM_FALSE)
            iq_chunk = np.frombuffer(status["iq_buf"], dtype=np.float32).view(np.complex64)
            all_iq_data_chunks.append(iq_chunk)

            progress = int(((i + 1) / 10) * 100)
            TASK_MANAGER[task_id].update({'progress': progress, 'message': f"采集中... {progress}%"})
            logger.info(f"[任务 {task_id}] {TASK_MANAGER[task_id]['message']}")

        # 3. 数据拼接与保存
        logger.info(f"[任务 {task_id}] 数据采集完毕，正在拼接和保存...")
        final_iq_data = np.concatenate(all_iq_data_chunks)
        save_iq_data(final_iq_data, params)

        TASK_MANAGER[task_id].update({'status': 'completed', 'progress': 100, 'message': '采集成功完成。'})
        logger.info(f"[任务 {task_id}] 采集流程正常结束。")

    except Exception as e:
        error_msg = f"采集过程中发生错误: {e}"
        logger.error(f"[任务 {task_id}] {error_msg}")
        TASK_MANAGER[task_id].update({'status': 'failed', 'message': error_msg})

    finally:
        logger.info(f"[任务 {task_id}] 采集线程已结束。")


# --- API Endpoints: 设备与采集控制 ---
@app.post("/api/device/connect", tags=["设备管理"])
def connect_device():
    global DEVICE_HANDLE
    if DEVICE_HANDLE:
        return {"status": "success", "message": "设备已经连接，无需重复操作。"}
    try:
        status = sm_open_device()
        DEVICE_HANDLE = status["device"]
        logger.info(f"设备连接成功，句柄: {DEVICE_HANDLE}")
        return {"status": "success", "message": "设备连接成功。"}
    except Exception as e:
        logger.error(f"设备连接失败: {e}")
        raise HTTPException(status_code=500, detail=f"设备连接失败: {e}")


@app.post("/api/device/disconnect", tags=["设备管理"])
def disconnect_device():
    global DEVICE_HANDLE
    if not DEVICE_HANDLE:
        return {"status": "success", "message": "设备本就未连接。"}
    try:
        is_task_running = any(t['status'] == 'running' for t in TASK_MANAGER.values())
        if is_task_running:
            raise HTTPException(status_code=400, detail="有采集任务正在运行，无法断开设备。")

        sm_close_device(DEVICE_HANDLE)
        logger.info(f"设备已断开连接，句柄: {DEVICE_HANDLE}")
        DEVICE_HANDLE = None
        return {"status": "success", "message": "设备已成功断开。"}
    except Exception as e:
        logger.error(f"断开设备时出错: {e}")
        raise HTTPException(status_code=500, detail=f"断开设备时出错: {e}")


@app.post("/api/capture/start", tags=["采集控制"], status_code=202)
def start_capture_task(params: CaptureParams):
    if not DEVICE_HANDLE:
        raise HTTPException(status_code=400, detail="设备未连接，请先调用 /api/device/connect")

    task_id = f"task_{datetime.datetime.now().strftime('%Y%m%d%H%M%S%f')}"
    TASK_MANAGER[task_id] = {
        'status': 'running', 'progress': 0, 'message': '任务已启动，正在初始化...',
        'stop_event': threading.Event(), 'params': params.dict()
    }
    thread = threading.Thread(target=capture_worker, args=(task_id, params))
    thread.start()
    logger.info(f"已创建并启动新任务: {task_id}")
    return {"status": "accepted", "message": "采集任务已启动", "task_id": task_id}


@app.get("/api/capture/status/{task_id}", tags=["采集控制"])
def get_task_status(task_id: str):
    task = TASK_MANAGER.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="未找到指定的任务ID")
    return {"task_id": task_id, "status": task['status'], "progress": task['progress'], "message": task['message']}


@app.post("/api/capture/stop/{task_id}", tags=["采集控制"])
def stop_capture_task(task_id: str):
    task = TASK_MANAGER.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="未找到指定的任务ID")
    if task['status'] != 'running':
        return {"status": "ignored", "message": f"任务当前状态为 {task['status']}，无法停止。"}
    task['stop_event'].set()
    logger.info(f"已向任务 {task_id} 发送停止信号。")
    return {"status": "accepted", "message": "停止指令已发送，任务将尽快中止。"}


# --- API Endpoints: AI模型推理 ---
@app.post("/predict/cable_type_batch", response_model=List[Layer1ResponseItem], tags=["AI模型推理"])
async def predict_cable_type_batch(request: BatchRequest):
    model = MODELS.get('layer1_cable_type')
    if model is None or predict_single_cable_type is None:
        raise HTTPException(status_code=500, detail="第一层分类模型或处理函数未成功加载")

    results = []
    for path in request.iq_file_paths:
        prediction = predict_single_cable_type(path, model)
        results.append({
            "file_path": path,
            "cable_type": prediction["cable_type"],
            "confidence": prediction["confidence"]
        })
    logger.info(f"第一层分类完成，处理了 {len(results)} 个文件。")
    return results


@app.post("/process_batch/serial", response_model=Layer2Response, tags=["AI模型推理"])
async def process_serial_batch(request: BatchRequest, http_request: Request):
    model = MODELS.get('layer2_serial')
    if model is None or generate_serial_svg is None:
        raise HTTPException(status_code=500, detail="串行线波特率识别模型或处理函数未成功加载")

    logger.info(f"收到串行线批量处理请求，文件数: {len(request.iq_file_paths)}")
    try:
        svg_filepath = generate_serial_svg(request.iq_file_paths, model, OUTPUT_DIR)
        if svg_filepath is None:
            raise HTTPException(status_code=400, detail="处理失败，没有生成任何结果图。")

        svg_filename = os.path.basename(svg_filepath)
        # 使用 request.base_url 来构建完整的URL
        base_url = str(http_request.base_url)
        svg_url = f"{base_url}{OUTPUT_DIR}/{svg_filename}"

        logger.info(f"串行线处理完成，SVG可访问URL: {svg_url}")
        return Layer2Response(
            svg_url=svg_url,
            message=f"成功处理 {len(request.iq_file_paths)} 个串行线样本。"
        )
    except Exception as e:
        logger.error(f"处理串行线样本时发生错误: {e}")
        raise HTTPException(status_code=500, detail=f"处理串行线样本失败: {str(e)}")


@app.post("/predict/network_protocol", tags=["AI模型推理"])
async def predict_network_protocol(request: BatchRequest):
    raise HTTPException(status_code=501, detail="网线协议识别功能尚未实现")


@app.post("/predict/vga", tags=["AI模型推理"])
async def predict_vga(request: BatchRequest):
    raise HTTPException(status_code=501, detail="VGA信号分析功能尚未实现")


@app.post("/predict/twisted_pair", tags=["AI模型推理"])
async def predict_twisted_pair(request: BatchRequest):
    raise HTTPException(status_code=501, detail="被复线信号分析功能尚未实现")


# --- WebSocket ---
@app.websocket("/ws/status/{task_id}")
async def websocket_endpoint(websocket: WebSocket, task_id: str):
    await websocket.accept()
    if task_id not in TASK_MANAGER:
        await websocket.close(code=1008, reason="Task ID not found")
        return
    try:
        while TASK_MANAGER[task_id]['status'] == 'running':
            await websocket.send_json(get_task_status(task_id))
            await asyncio.sleep(1)
        await websocket.send_json(get_task_status(task_id))
    except WebSocketDisconnect:
        logger.info(f"客户端断开了与任务 {task_id} 的WebSocket连接。")
    finally:
        await websocket.close()


if __name__ == "__main__":
    TASK_MANAGER.clear()
    logger.info("服务器启动，任务管理器已清空。")
    uvicorn.run(app, host="0.0.0.0", port=5000)
