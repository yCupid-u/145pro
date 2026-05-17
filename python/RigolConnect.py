import pyvisa
import numpy as np
import math
import time


class RigolMSO8204:
    def __init__(self, ip='TCPIP0::192.168.1.10::INSTR', timeout=60000):
        self.ip = ip
        self.scope = None
        self.timeout = timeout
        self.sample_depth_map = {
            '1k': 1e3,
            '10k': 1e4,
            '100k': 1e5,
            '1M': 1e6,
            '10M': 1e7,
            '25M': 25e6,
            '50M': 5e7,
            '100M': 1e8,
            '125M': 125e6
        }

    def device_open(self):
        if self.scope is not None:
            print("设备已连接，无需重复连接。")
            return
        self.rm = pyvisa.ResourceManager()
        self.scope = self.rm.open_resource(self.ip)
        self.scope.timeout = self.timeout
        print("已连接示波器。")

    def storage_waveform(self, channel, sample_depth, sample_rate):
        try:
            self.scope.write(":RUN")
            self.scope.write("*CLS")
            self.scope.write(":AUTO")
            self.scope.write(":ACQ:TYPE NORMal")

            # 设置采集深度
            self.scope.write(f":ACQuire:MDEPth {sample_depth}")
            sample_depth_int = self.sample_depth_map.get(sample_depth)
            scope_scale = sample_depth_int / sample_rate / 10
            self.scope.write(f":TIMebase:MAIN:SCALe {scope_scale}")
            self.scope.query("*OPC?")  # 等待设置完成
            time.sleep(1)

            # 调整采样率
            real_rate = float(self.scope.query(":ACQ:SRAT?"))
            while real_rate != sample_rate:
                print(f"当前采样率为 {real_rate / 1e6:.3f} MSa/s，目标 {sample_rate / 1e6:.3f} MSa/s")
                N = math.floor(sample_rate / real_rate)
                scope_scale /= N
                self.scope.write(f":TIMebase:MAIN:SCALe {scope_scale}")
                time.sleep(1)
                real_rate = float(self.scope.query(":ACQ:SRAT?"))
                self.scope.query("*OPC?")  # 等待设置完成

            print("采样率已匹配。")

            # 设置触发
            self.scope.write(":TRIGger:MODE EDGE")
            self.scope.write(f":TRIGger:EDGE:SOURce CHAN{channel[0]}")
            self.scope.write(":TRIGger:EDGE:LEVel 0.1")

            # 单次采集
            self.scope.write(":SING")
            print("等待触发采集完成...")
            while self.scope.query(":TRIGger:STATus?").strip() != "STOP":
                time.sleep(0.1)

            print("采集完成，准备读取数据...")
            time.sleep(1)  # 给仪器准备数据的时间

            results = {}
            for ch in channel:
                if ch not in (1, 2):
                    raise ValueError("仅支持 CH1 和 CH2")
                self.scope.write(f":WAV:SOUR CHAN{ch}")
                self.scope.write(":WAV:MODE RAW")
                self.scope.write(":WAV:FORM WORD")
                self.scope.write(f":WAVeform:POINts {int(sample_depth_int)}")

                # 读取波形
                data = self.scope.query_binary_values(
                    ":WAV:DATA?", datatype='H', is_big_endian=True, container=np.array
                )

                # 获取通道刻度参数
                offset = float(self.scope.query(f":CHAN{ch}:OFFS?"))
                yref = float(self.scope.query(":WAV:YREF?"))
                yinc = float(self.scope.query(":WAV:YINC?"))

                v_array = (data - yref) * yinc - offset
                results[ch] = v_array

            # 保存数据
            np.savetxt("resources/waveform_3.csv", np.array(list(results.values())), delimiter=",")
            self.scope.write(":RUN")
            print("波形数据已保存")
        except Exception as e:
            print(f"示波器采集失败: {e}")

    def device_close(self):
        if self.scope:
            self.scope.close()
        if hasattr(self, 'rm'):
            self.rm.close()
        print("已关闭示波器连接。")


if __name__ == "__main__":
    device = RigolMSO8204()
    device.device_open()
    device.storage_waveform(channel=(1,), sample_depth='10M', sample_rate=250e6)
    device.device_close()
