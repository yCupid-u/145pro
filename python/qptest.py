import pyvisa
import numpy as np
import time
import uvicorn
from fastapi import FastAPI, HTTPException, Body
from pydantic import BaseModel, Field
from typing import Tuple, Literal


# --- Pydantic Models for Request and Response ---
# 使用 Pydantic 模型来定义和验证 API 的输入和输出数据

class ConnectionRequest(BaseModel):
    """定义连接请求的模型，包含 IP 地址"""
    ip: str = Field(default='TCPIP0::192.168.1.10::INSTR', description="示波器的 VISA 资源地址")


class CaptureRequest(BaseModel):
    """定义采集请求的模型"""
    channel: Tuple[int, ...] = Field(..., description="要采集的通道元组，例如 (1,) 或 (1, 2)")
    sample_depth: Literal['1k', '10k', '100k', '1M', '10M', '25M', '50M', '100M', '125M'] = Field(...,
                                                                                                  description="存储深度")
    sample_rate: float = Field(..., gt=0, description="目标采样率 (Hz)，例如 250e6")


# --- Rigol Oscilloscope Controller Class ---
# 这里是您提供的核心控制代码，基本保持不变

class RigolMSO8204:
    """
    用于控制 Rigol MSO8204 系列示波器的类。
    """

    def __init__(self, ip='TCPIP0::192.168.1.10::INSTR', timeout=60000):
        self.ip = ip
        self.scope = None
        self.rm = None
        self.timeout = timeout
        self.sample_depth_map = {
            '1k': 1e3, '10k': 1e4, '100k': 1e5, '1M': 1e6, '10M': 1e7,
            '25M': 25e6, '50M': 5e7, '100M': 1e8, '125M': 125e6
        }

    def device_open(self, ip: str):
        """连接到示波器。"""
        if self.scope is not None:
            return "设备已连接，无需重复连接。"
        try:
            self.ip = ip
            self.rm = pyvisa.ResourceManager()
            self.scope = self.rm.open_resource(self.ip)
            self.scope.timeout = self.timeout
            self.scope.write("*RST")
            idn = self.scope.query("*IDN?")
            return f"成功连接到示波器: {idn.strip()}"
        except Exception as e:
            self.scope = None
            # 在 API 中，抛出异常是更好的错误处理方式
            raise HTTPException(status_code=500, detail=f"连接示波器失败: {e}")

    def storage_waveform(self, channel, sample_depth, sample_rate):
        """执行波形采集和存储的核心函数。"""
        if self.scope is None:
            raise HTTPException(status_code=400, detail="设备未连接，请先调用 /connect 接口。")

        try:
            self.scope.write(":RUN")
            self.scope.write("*CLS")

            self.scope.write(":AUTO")
            time.sleep(5)

            self.scope.write(":ACQ:TYPE NORMal")
            self.scope.write(f":ACQuire:MDEPth {sample_depth}")
            sample_depth_int = self.sample_depth_map.get(sample_depth)
            if sample_depth_int is None:
                raise ValueError(f"不支持的存储深度: {sample_depth}")

            scope_scale = sample_depth_int / sample_rate / 10
            self.scope.write(f":TIMebase:MAIN:SCALe {scope_scale}")
            self.scope.query("*OPC?")
            time.sleep(1)

            real_rate = float(self.scope.query(":ACQ:SRAT?"))
            while abs(real_rate - sample_rate) / sample_rate > 0.01:
                ratio = real_rate / sample_rate
                scope_scale *= ratio
                self.scope.write(f":TIMebase:MAIN:SCALe {scope_scale}")
                self.scope.query("*OPC?")
                time.sleep(1)
                real_rate = float(self.scope.query(":ACQ:SRAT?"))

            trigger_channel = channel[0]
            self.scope.write(":TRIGger:MODE EDGE")
            self.scope.write(f":TRIGger:EDGE:SOURce CHAN{trigger_channel}")
            v_offset = float(self.scope.query(f":CHAN{trigger_channel}:OFFS?"))
            self.scope.write(f":TRIGger:EDGE:LEVel {v_offset}")

            self.scope.write(":SING")

            timeout_seconds = 10
            start_time = time.time()
            while True:
                trigger_status = self.scope.query(":TRIGger:STATus?").strip()
                if trigger_status == "STOP":
                    break
                if time.time() - start_time > timeout_seconds:
                    self.scope.write(":TFORce")
                    time.sleep(2)
                    if self.scope.query(":TRIGger:STATus?").strip() == "STOP":
                        break
                    else:
                        raise TimeoutError(f"示波器触发失败。当前状态: {trigger_status}")
                time.sleep(0.2)

            results = {}
            for ch in channel:
                if ch not in (1, 2, 3, 4):
                    raise ValueError(f"不支持的通道: {ch}")

                self.scope.write(f":WAV:SOUR CHAN{ch}")
                self.scope.write(":WAV:MODE RAW")
                self.scope.write(":WAV:FORM WORD")

                points_to_read = int(sample_depth_int)
                self.scope.write(f":WAVeform:POINts {points_to_read}")

                data = self.scope.query_binary_values(
                    ":WAV:DATA?", datatype='h', is_big_endian=False, container=np.array
                )

                y_offset = float(self.scope.query(f":CHAN{ch}:OFFS?"))
                y_ref = float(self.scope.query(":WAV:YREF?"))
                y_inc = float(self.scope.query(":WAV:YINC?"))
                v_array = (data - y_ref) * y_inc - y_offset
                results[ch] = v_array

            output_filename = f"waveform_{int(time.time())}.csv"
            output_data = np.column_stack(list(results.values()))
            np.savetxt(output_filename, output_data, delimiter=",", header=','.join([f'CH{k}' for k in results.keys()]),
                       comments='')

            self.scope.write(":RUN")
            return f"波形数据已成功保存到 {output_filename}"

        except Exception as e:
            if self.scope:
                self.scope.write(":RUN")
            raise HTTPException(status_code=500, detail=f"示波器采集或数据处理失败: {e}")

    def device_close(self):
        """关闭与示波器的连接。"""
        if self.scope:
            self.scope.close()
            self.scope = None
        if self.rm:
            self.rm.close()
            self.rm = None
        return "已关闭示波器连接。"


# --- FastAPI App Initialization ---

app = FastAPI(
    title="Rigol Oscilloscope API",
    description="一个通过 HTTP 请求控制 Rigol 示波器进行波形采集的 API",
    version="1.0.0",
)

# 创建一个全局的设备实例，以便在多个 API 请求之间保持连接状态
device = RigolMSO8204()


# --- API Endpoints ---

@app.post("/connect", tags=["Connection"], summary="连接示波器")
def connect_device(request: ConnectionRequest):
    """
    初始化并连接到指定 IP 地址的示波器。
    """
    message = device.device_open(request.ip)
    return {"status": "connected", "message": message}


@app.post("/disconnect", tags=["Connection"], summary="断开示波器连接")
def disconnect_device():
    """
    关闭与示波器的连接。
    """
    message = device.device_close()
    return {"status": "disconnected", "message": message}


@app.get("/status", tags=["Status"], summary="获取连接状态")
def get_status():
    """
    检查当前是否已连接到示波器。
    """
    if device.scope:
        return {"status": "connected", "ip": device.ip}
    else:
        return {"status": "disconnected"}


@app.post("/capture", tags=["Action"], summary="采集波形")
def capture_waveform(request: CaptureRequest):
    """
    根据指定的参数执行一次波形采集，并将数据保存到 CSV 文件。
    """
    message = device.storage_waveform(
        channel=request.channel,
        sample_depth=request.sample_depth,
        sample_rate=request.sample_rate
    )
    return {"status": "success", "message": message}


# --- PyCharm 启动入口 ---
if __name__ == "__main__":
    # 1. 确保已安装必要的库:
    #    pip install fastapi "uvicorn[standard]" pyvisa numpy
    #
    # 2. 在 PyCharm 中直接运行此文件 (main.py)
    #
    # 3. 在浏览器中打开 http://127.0.0.1:8000/docs 即可看到 API 文档并进行交互测试。

    # 使用 uvicorn 启动 FastAPI 应用
    # host="0.0.0.0" 让服务在你的本地网络中可访问
    uvicorn.run(app, host="0.0.0.0", port=8000)
