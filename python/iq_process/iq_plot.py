# -*- coding: utf-8 -*-

# This example configures the receiver for IQ acquisition and plots
# the spectrum of a single IQ acquisition.

# from smdevice.sm_api import *  # 导入与信号接收设备交互所需的API
from sm_api import *

from scipy.signal import get_window  # 用于生成窗口函数
import matplotlib.pyplot as plt  # 用于绘图
import seaborn as sns

sns.set()  # 设置绘图风格
import numpy as np  # 用于数值计算


def iq():
    """
    主函数，负责打开设备、配置参数、执行IQ数据捕获、进行FFT并绘制频谱图。
    """
    # 打开设备并获取句柄
    handle = sm_open_networked_device(SM200_ADDR_ANY, SM200_DEFAULT_ADDR, SM200_DEFAULT_PORT)["device"]
    # handle = sm_open_device()["device"]

    # 配置设备参数
    sm_set_IQ_center_freq(handle, 30e6)  # 设置中心频率为10GHz
    sm_set_IQ_sample_rate(handle, 64)  # 设置解调系数为64
    sm_set_IQ_bandwidth(handle, SM_TRUE, 5e6)  # 设置带宽为50MHz

    # 初始化设备为IQ模式
    sm_configure(handle, SM_MODE_IQ)

    # 获取IQ数据
    iq_buf = sm_get_IQ(handle, 16384, 0, SM_TRUE)["iq_buf"]  # 获取16384个IQ样本

    # 不再需要设备，关闭连接
    sm_close_device(handle)

    # 现在让我们进行FFT并绘制频谱图

    # 创建Hamming窗
    window = get_window('hamming', len(iq_buf))
    # 归一化窗口
    window *= len(window) / sum(window)

    # 应用窗口，进行FFT，归一化FFT输出
    iq_data_FFT = np.fft.fftshift(np.fft.fft(iq_buf * window) / len(window))

    # 转换为dBm并绘图
    plt.plot(10 * np.log10(iq_data_FFT.real ** 2 + iq_data_FFT.imag ** 2))
    plt.title("Spectrum of IQ Data")
    plt.xlabel("Frequency (Hz)")
    plt.ylabel("Magnitude (dBm)")
    plt.grid(True)
    plt.show()


if __name__ == "__main__":
    iq()  # 如果脚本作为主模块运行，则调用iq函数开始捕获过程