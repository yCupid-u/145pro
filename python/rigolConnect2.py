import pyvisa
import numpy as np
import time
import uvicorn
from fastapi import FastAPI, HTTPException, Body
from pydantic import BaseModel, Field
from typing import Tuple, Literal
import logging

# --- Basic Logging Configuration ---
# 配置日志记录，方便调试时查看程序运行状态
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


# --- Pydantic Models for Request and Response ---
# 使用 Pydantic 模型来定义和验证 API 的输入和输出数据。
# 这样做的好处是：
# 1. 类型提示和验证：确保传入 API 的数据是正确的类型和格式。
# 2. 自动生成文档：FastAPI 会根据这些模型自动生成交互式 API 文档 (Swagger UI)。

class ConnectionRequest(BaseModel):
    """定义连接请求的模型，包含 IP 地址"""
    # Field 用于提供额外的元数据，如默认值、描述等
    ip: str = Field(default='TCPIP0::192.168.1.10::INSTR', description="示波器的 VISA 资源地址")


class CaptureRequest(BaseModel):
    """定义采集请求的模型"""
    # 使用 Tuple[int, ...] 来允许多个通道，例如 (1,) 或 (1, 2, 4)
    channel: Tuple[int, ...] = Field(..., description="要采集的通道元组，例如 (1,) 或 (1, 2)")
    # 使用 Literal 类型来限制 sample_depth 只能是预定义的值之一
    sample_depth: Literal['1k', '10k', '100k', '1M', '10M', '25M', '50M', '100M', '125M'] = Field(...,
                                                                                                  description="存储深度")
    # gt=0 表示 sample_rate 必须大于 0
    sample_rate: float = Field(..., gt=0, description="目标采样率 (Hz)，例如 250e6 (表示 250 MSa/s)")


# --- Rigol Oscilloscope Controller Class ---

class RigolMSO8204:
    """
    用于控制 Rigol MSO8204 系列示波器的类。
    封装了所有与设备交互的底层逻辑。
    """

    def __init__(self, ip='TCPIP0::192.168.1.10::INSTR', timeout=60000):
        """
        初始化控制器。
        :param ip: 示波器的 VISA 资源地址。
        :param timeout: VISA 操作的超时时间 (毫秒)。对于大数据量传输，需要设置较长的超时时间。
        """
        self.ip = ip
        self.scope = None  # VISA 资源对象
        self.rm = None     # VISA 资源管理器
        self.timeout = timeout
        # 创建一个字典，用于将字符串表示的存储深度映射到实际的数值
        self.sample_depth_map = {
            '1k': 1e3, '10k': 1e4, '100k': 1e5, '1M': 1e6, '10M': 1e7,
            '25M': 25e6, '50M': 5e7, '100M': 1e8, '125M': 125e6
        }

    def device_open(self, ip: str):
        """连接到示波器。"""
        if self.scope is not None:
            logging.info("设备已连接，无需重复连接。")
            return "设备已连接，无需重复连接。"
        try:
            self.ip = ip
            logging.info(f"正在尝试连接到: {self.ip}...")
            self.rm = pyvisa.ResourceManager()
            self.scope = self.rm.open_resource(self.ip)
            self.scope.timeout = self.timeout
            # *RST: 重置示波器到默认设置，确保一个干净的初始状态
            self.scope.write("*RST")
            # *IDN?: 查询设备身份信息，用于确认连接是否成功
            idn = self.scope.query("*IDN?")
            logging.info(f"成功连接到示波器: {idn.strip()}")
            return f"成功连接到示波器: {idn.strip()}"
        except Exception as e:
            self.scope = None
            logging.error(f"连接示波器失败: {e}")
            # 在 API 中，通过抛出 HTTPException 来向客户端返回详细的错误信息和状态码
            raise HTTPException(status_code=500, detail=f"连接示波器失败: {e}")

    def storage_waveform(self, channel, sample_depth, sample_rate):
        """执行波形采集和存储的核心函数。"""
        if self.scope is None:
            raise HTTPException(status_code=400, detail="设备未连接，请先调用 /connect 接口。")

        try:
            # --- 步骤 1: 初始化示波器状态 ---
            self.scope.write(":RUN") # 确保示波器处于运行状态
            self.scope.write("*CLS") # 清除状态寄存器和错误队列

            # --- 步骤 2: 自动设置以获得初步的波形视图 ---
            logging.info("执行自动设置 (AUTO)...")
            self.scope.write(":AUTO")
            time.sleep(5) # 等待自动设置完成

            # --- 步骤 3: 配置采集参数 ---
            logging.info(f"配置采集参数: 存储深度={sample_depth}, 目标采样率={sample_rate} Hz")
            self.scope.write(":ACQ:TYPE NORMal") # 设置采集模式为普通模式
            self.scope.write(f":ACQuire:MDEPth {sample_depth}") # 设置存储深度
            sample_depth_int = self.sample_depth_map.get(sample_depth)
            if sample_depth_int is None:
                raise ValueError(f"不支持的存储深度: {sample_depth}")

            # --- 步骤 4: 调整时基以逼近目标采样率 ---
            # 示波器的采样率由 时基(Timebase Scale) 和 存储深度(Memory Depth) 共同决定。
            # 公式: Sample Rate = Memory Depth / (Timebase Scale * 10)
            # 因此，要达到目标采样率，我们需要反算出合适的时基。
            scope_scale = sample_depth_int / sample_rate / 10
            self.scope.write(f":TIMebase:MAIN:SCALe {scope_scale}")
            self.scope.query("*OPC?") # 等待上一条命令执行完毕
            time.sleep(1)

            # 循环检查并微调，直到实际采样率与目标采样率误差在 1% 以内
            real_rate = float(self.scope.query(":ACQ:SRAT?"))
            logging.info(f"初始时基设置后，实际采样率: {real_rate} Hz")
            while abs(real_rate - sample_rate) / sample_rate > 0.01:
                ratio = real_rate / sample_rate
                scope_scale *= ratio
                self.scope.write(f":TIMebase:MAIN:SCALe {scope_scale}")
                self.scope.query("*OPC?")
                time.sleep(1)
                real_rate = float(self.scope.query(":ACQ:SRAT?"))
                logging.info(f"微调时基后，实际采样率: {real_rate} Hz")

            # --- 步骤 5: 设置触发 ---
            trigger_channel = channel[0] # 使用元组中的第一个通道作为触发源
            logging.info(f"设置触发: 边沿触发，源=CHAN{trigger_channel}")
            self.scope.write(":TRIGger:MODE EDGE")
            self.scope.write(f":TRIGger:EDGE:SOURce CHAN{trigger_channel}")
            # 将触发电平设置为通道的垂直偏移量（通常是信号的中心），以增加触发成功率
            v_offset = float(self.scope.query(f":CHAN{trigger_channel}:OFFS?"))
            self.scope.write(f":TRIGger:EDGE:LEVel {v_offset}")

            # --- 步骤 6: 执行单次采集并等待触发 ---
            logging.info("启动单次采集 (SINGLE)，等待触发...")
            self.scope.write(":SING")

            # 等待采集停止，设置一个超时时间以防万一
            timeout_seconds = 15
            start_time = time.time()
            while True:
                trigger_status = self.scope.query(":TRIGger:STATus?").strip()
                if trigger_status == "STOP":
                    logging.info("触发成功，采集完成。")
                    break
                if time.time() - start_time > timeout_seconds:
                    logging.warning("等待触发超时，尝试强制触发 (TFORce)。")
                    self.scope.write(":TFORce")
                    time.sleep(2) # 等待强制触发完成
                    if self.scope.query(":TRIGger:STATus?").strip() == "STOP":
                        logging.info("强制触发成功，采集完成。")
                        break
                    else:
                        raise TimeoutError(f"示波器触发失败。当前状态: {trigger_status}")
                time.sleep(0.2)

            # --- 步骤 7: 读取波形数据 ---
            results = {}
            for ch in channel:
                if ch not in (1, 2, 3, 4):
                    raise ValueError(f"不支持的通道: {ch}")

                logging.info(f"正在从通道 {ch} 读取数据...")
                self.scope.write(f":WAV:SOUR CHAN{ch}") # 设置波形源
                self.scope.write(":WAV:MODE RAW")       # 设置读取模式为原始数据
                self.scope.write(":WAV:FORM WORD")      # 设置数据格式为 16 位整数 (WORD)

                # 确保读取的点数与存储深度一致
                points_to_read = int(sample_depth_int)
                self.scope.write(f":WAVeform:POINts {points_to_read}")

                # 读取二进制数据，这比读取 ASCII 码快得多
                data = self.scope.query_binary_values(
                    ":WAV:DATA?", datatype='h', is_big_endian=False, container=np.array
                )
                logging.info(f"成功从通道 {ch} 读取 {len(data)} 个数据点。")

                # --- 步骤 8: 将原始数据转换为电压值 ---
                # 这是根据示波器编程手册的标准转换公式
                y_offset = float(self.scope.query(f":CHAN{ch}:OFFS?")) # 垂直偏移
                y_ref = float(self.scope.query(":WAV:YREF?"))         # 垂直参考点
                y_inc = float(self.scope.query(":WAV:YINC?"))         # 垂直增量 (每一点代表的电压)
                v_array = (data - y_ref) * y_inc - y_offset
                results[ch] = v_array

            # --- 步骤 9: 保存数据到 CSV 文件 ---
            output_filename = f"waveform_{int(time.time())}.csv"
            logging.info(f"正在将数据保存到文件: {output_filename}")
            # 使用 np.column_stack 将多个通道的数据合并为多列
            output_data = np.column_stack(list(results.values()))
            # 生成 CSV 文件头，例如 "CH1,CH2"
            header = ','.join([f'CH{k}' for k in results.keys()])
            np.savetxt(output_filename, output_data, delimiter=",", header=header, comments='')

            # --- 步骤 10: 恢复示波器运行 ---
            self.scope.write(":RUN")
            return f"波形数据已成功保存到 {output_filename}"

        except Exception as e:
            # 如果在采集过程中发生任何错误，确保示波器恢复运行状态
            if self.scope:
                self.scope.write(":RUN")
            logging.error(f"示波器采集或数据处理失败: {e}")
            raise HTTPException(status_code=500, detail=f"示波器采集或数据处理失败: {e}")

    def device_close(self):
        """关闭与示波器的连接。"""
        if self.scope:
            self.scope.close()
            self.scope = None
            logging.info("已关闭示波器资源。")
        if self.rm:
            self.rm.close()
            self.rm = None
            logging.info("已关闭 VISA 资源管理器。")
        return "已关闭示波器连接。"


# --- FastAPI App Initialization ---

app = FastAPI(
    title="Rigol Oscilloscope API",
    description="一个通过 HTTP 请求控制 Rigol 示波器进行波形采集的 API。使用前请确保设备在同一局域网内。",
    version="1.0.0",
)

# 创建一个全局的设备实例，以便在多个 API 请求之间保持连接状态。
# 这样就不需要在每次请求时都重新连接设备。
device = RigolMSO8204()


# --- API Endpoints ---
# 使用 tags 对 API 进行分组，在文档中会显得更清晰。

@app.post("/connect", tags=["Connection"], summary="连接示波器")
def connect_device(request: ConnectionRequest):
    """
    初始化并连接到指定 IP 地址的示波器。
    这是所有操作的第一步。
    """
    message = device.device_open(request.ip)
    return {"status": "connected", "message": message}


@app.post("/disconnect", tags=["Connection"], summary="断开示波器连接")
def disconnect_device():
    """
    安全地关闭与示波器的连接。
    在程序结束时调用此接口是个好习惯。
    """
    message = device.device_close()
    return {"status": "disconnected", "message": message}


@app.get("/status", tags=["Status"], summary="获取连接状态")
def get_status():
    """
    检查当前是否已连接到示波器。
    可以用来监控服务和设备的状态。
    """
    if device.scope:
        return {"status": "connected", "ip": device.ip, "message": "设备已连接"}
    else:
        return {"status": "disconnected", "message": "设备未连接"}


@app.post("/capture", tags=["Action"], summary="采集波形")
def capture_waveform(request: CaptureRequest):
    """
    根据指定的参数（通道、存储深度、采样率）执行一次波形采集。
    成功后，数据将被保存到服务器本地的一个 CSV 文件中。
    """
    # 直接调用设备实例的方法，传入请求体中的参数
    message = device.storage_waveform(
        channel=request.channel,
        sample_depth=request.sample_depth,
        sample_rate=request.sample_rate
    )
    return {"status": "success", "message": message}


# --- Application Startup Entry ---
if __name__ == "__main__":
    # ==================================================================
    # --- 运行说明 ---
    #
    # 1. **安装依赖库**:
    #    在终端中运行:
    #    pip install fastapi "uvicorn[standard]" pyvisa numpy
    #
    # 2. **运行本文件**:
    #    可以直接在 PyCharm 或其他 IDE 中点击 "Run"，或者在终端中运行:
    #    uvicorn main:app --reload
    #    (假设文件名是 main.py)
    #
    # 3. **访问 API 文档**:
    #    启动后，在浏览器中打开 http://127.0.0.1:8000/docs
    #    你将看到一个交互式的 API 文档页面 (Swagger UI)。
    #
    # 4. **使用步骤**:
    #    a. 在文档页面找到 `/connect` 接口，输入示波器的 IP 地址，点击 "Execute"。
    #    b. 连接成功后，找到 `/capture` 接口，填入你想要的通道、存储深度和采样率，点击 "Execute"。
    #    c. 程序将在运行此脚本的目录下生成一个 `waveform_xxx.csv` 文件。
    #    d. 使用完毕后，可以调用 `/disconnect` 接口断开连接。
    #
    # ==================================================================

    # 使用 uvicorn 启动 FastAPI 应用
    # host="0.0.0.0" 表示服务将监听所有网络接口。
    # 这意味着不仅你的电脑本机 (127.0.0.1) 可以访问，
    # 同一局域网内的其他设备也可以通过你电脑的局域网 IP 地址 (例如 192.168.1.x) 来访问这个 API。
    # 这对于远程控制非常有用。
    uvicorn.run(app, host="0.0.0.0", port=8000)
