# -*- coding: utf-8 -*-
from sm_api import *
from scipy.signal import get_window
import matplotlib.pyplot as plt
import numpy as np
import matplotlib
matplotlib.use('TkAgg') # 为显示数据，必须有


def iq():
    handle = sm_open_networked_device(SM200_ADDR_ANY, SM200_DEFAULT_ADDR, SM200_DEFAULT_PORT)["device"]

    # 配置参数
    center_freq = 30e6 # 中心频率30MHz
    sm_set_IQ_center_freq(handle, center_freq)
    sm_set_IQ_sample_rate(handle, 64) # 解调系数64
    bandwidth = 5e6 # 带宽5MHz
    sm_set_IQ_bandwidth(handle, SM_TRUE, bandwidth)
    sm_configure(handle, SM_MODE_IQ)

    # 获取IQ数据
    iq_buf = sm_get_IQ(handle, 16384, 0, SM_TRUE)["iq_buf"]
    sm_close_device(handle)

    # 计算实际采样率（假设为带宽的2倍，即奈奎斯特采样）
    sample_rate = 2 * bandwidth # 10MS/s


    # 生成频率轴（映射到实际射频频率）
    freq = np.fft.fftshift(np.fft.fftfreq(len(iq_buf), 1 / sample_rate)) + center_freq
    freq_mhz = freq / 1e6 # 转换为MHz

    # 计算FFT（加窗）
    window = get_window('hamming', len(iq_buf))
    window /= np.sum(window) # 归一化
    iq_fft = np.fft.fftshift(np.fft.fft(iq_buf * window))

    # 绘制频谱（dBm）
    plt.plot(freq_mhz, 10 * np.log10(np.abs(iq_fft) ** 2))
    plt.title(f"Spectrum (Center Freq: {center_freq / 1e6}MHz, BW: {bandwidth / 1e6}MHz)")
    plt.xlabel("Frequency (MHz)")
    plt.ylabel("Magnitude (dBm)")
    plt.grid(True)
    plt.show()


if __name__ == "__main__":
    iq()