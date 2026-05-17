# -*- coding: utf-8 -*-
from sm_api import *
from scipy.signal import get_window
import matplotlib.pyplot as plt
import numpy as np
import matplotlib
matplotlib.use('TkAgg')


def real_time_spectrum():
    # 打开设备
    handle = sm_open_networked_device(SM200_ADDR_ANY, SM200_DEFAULT_ADDR, SM200_DEFAULT_PORT)["device"]

    # 配置参数
    center_freq = 15e6  # 中心频率30MHz
    sm_set_IQ_center_freq(handle, center_freq)
    sm_set_IQ_sample_rate(handle, 64)  # 解调系数64
    bandwidth = 10e6  # 带宽
    sm_set_IQ_bandwidth(handle, SM_TRUE, bandwidth)
    sm_configure(handle, SM_MODE_IQ)

    # 设置FFT参数
    fft_size = 16384
    sample_rate = 2 * bandwidth  # 10MS/s

    # 生成频率轴（映射到实际射频频率）
    freq = np.fft.fftshift(np.fft.fftfreq(fft_size, 1 / sample_rate)) + center_freq
    freq_mhz = freq / 1e6  # 转换为MHz

    # 创建图形
    plt.ion()  # 开启交互模式
    fig, ax = plt.subplots(figsize=(10, 6))
    line, = ax.plot(freq_mhz, np.zeros_like(freq_mhz))
    ax.set_title(f"Real-Time Spectrum (Center Freq: {center_freq / 1e6}MHz, BW: {bandwidth / 1e6}MHz)")
    ax.set_xlabel("Frequency (MHz)")
    ax.set_ylabel("Magnitude (dBm)")
    ax.grid(True)
    ax.set_xlim([freq_mhz[0], freq_mhz[-1]])  # 确保x轴完整显示
    ax.set_ylim([-200, -150])  # 设置合理的y轴范围
    max = -10
    min = 0
    try:
        while True:
            # 获取IQ数据
            iq_data = sm_get_IQ(handle, fft_size, 0, SM_TRUE)["iq_buf"]

            # 计算FFT（加窗）
            window = get_window('hamming', len(iq_data))
            window /= np.sum(window)  # 归一化
            iq_fft = np.fft.fftshift(np.fft.fft(iq_data * window))

            # 转换为dBm
            spectrum = 10 * np.log10(np.abs(iq_fft) ** 2)

            # 更新图形
            line.set_ydata(spectrum)

            # 自动调整y轴范围
            current_max = np.max(spectrum)
            current_min = np.min(spectrum)
            if current_max > max:  # 如果接近上限
                max = current_max
            if current_min < min:  # 如果接近下限
                min = current_min

            ax.set_ylim([min, max])

            fig.canvas.draw()
            fig.canvas.flush_events()

            plt.pause(0.05)  # 控制刷新率

    except KeyboardInterrupt:
        print("Stopping real-time spectrum display...")
    finally:
        sm_close_device(handle)
        plt.ioff()
        plt.close()


if __name__ == "__main__":
    real_time_spectrum()