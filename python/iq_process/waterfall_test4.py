# -*- coding: utf-8 -*-
from sm_api import *
from scipy.signal import get_window
import matplotlib.pyplot as plt
import numpy as np
import matplotlib
from numpy import log
from scipy.fftpack import fft, fftshift
import sys
import time

matplotlib.use('TkAgg')


"""将IQ数据转为频谱数据"""
def time2fft(data_I, data_Q, fft_size):
    min_len = min(len(data_I), len(data_Q), fft_size)
    data_complex = np.array([complex(i, q) for i, q in zip(data_I[:min_len], data_Q[:min_len])])

    window = get_window('hamming', min_len)
    window /= np.sum(window)
    iq_fft = fftshift(fft(data_complex * window, fft_size))

    mag = 20 * log(np.abs(iq_fft) + 1e-5)
    return np.round(mag, 2)


def real_time_waterfall():
    # 打开设备
    handle = sm_open_networked_device(SM200_ADDR_ANY, SM200_DEFAULT_ADDR, SM200_DEFAULT_PORT)["device"]
    print("设备已连接，开始采集数据...")
    sys.stdout.flush()

    # 配置参数 - 修改为更合理的设置
    center_freq = 100e6  # 100MHz中心频率
    bandwidth = 20e6  # 20MHz带宽
    sample_rate = 256  # 25MHz采样率

    sm_set_IQ_center_freq(handle, center_freq)
    sm_set_IQ_sample_rate(handle, sample_rate)  # 设置解调系数为64
    sm_set_IQ_bandwidth(handle, SM_TRUE, bandwidth)
    sm_configure(handle, SM_MODE_IQ)

    # FFT参数
    fft_size = 2048  # 减小FFT大小提高速度
    freq = np.fft.fftshift(np.fft.fftfreq(fft_size, 1 / sample_rate)) + center_freq
    freq_mhz = freq / 1e6

    # 初始化图形
    plt.ion()
    fig, ax = plt.subplots(figsize=(12, 8))
    num_frames = 100  # 增加帧数使瀑布图更明显
    waterfall_data = np.zeros((num_frames, fft_size))

    ax.set_title(f"Real-time Waterfall (Center Freq: {center_freq / 1e6}MHz, BW: {bandwidth / 1e6}MHz)", fontsize=12)
    ax.set_xlabel("Frequency (MHz)", fontsize=10)
    ax.set_ylabel("Time (Frames)", fontsize=10)
    ax.grid(True)

    try:
        frame_count = 0
        # 设置合理的初始幅度范围
        min_mag, max_mag = -120, -30
        im = None
        start_time = time.time()

        while True:
            # 获取并处理数据
            iq_data = sm_get_IQ(handle, fft_size, 0, SM_TRUE)["iq_buf"]
            if len(iq_data) < 2:
                continue

            data_I, data_Q = iq_data[::2], iq_data[1::2]
            spectrum = time2fft(data_I, data_Q, fft_size)

            # 更新瀑布图数据
            waterfall_data = np.roll(waterfall_data, -1, axis=0)
            waterfall_data[-1, :] = spectrum

            # 计算帧率
            frame_count += 1
            elapsed_time = time.time() - start_time
            fps = frame_count / elapsed_time if elapsed_time > 0 else 0

            # 更新图像
            if im is None:
                im = ax.imshow(waterfall_data, cmap='jet', aspect='auto',
                               extent=[freq_mhz[0], freq_mhz[-1], 0, num_frames],
                               origin='lower', vmin=min_mag, vmax=max_mag)
                cbar = fig.colorbar(im, ax=ax, label='Magnitude (dB)')
                cbar.ax.tick_params(labelsize=8)
            else:
                im.set_data(waterfall_data)
                im.set_extent([freq_mhz[0], freq_mhz[-1], 0, num_frames])
                im.set_clim(min_mag, max_mag)

            # 优化显示
            ax.set_title(f"Real-time Waterfall ({center_freq / 1e6}MHz, BW:{bandwidth / 1e6}MHz) - FPS: {fps:.1f}")
            fig.canvas.draw()
            fig.canvas.flush_events()

            # 控制刷新率
            plt.pause(0.05)  # 约20FPS

    except KeyboardInterrupt:
        print("\n用户中断采集...")
    finally:
        sm_close_device(handle)
        plt.ioff()
        plt.close()
        print(f"设备已关闭，共处理 {frame_count} 帧，平均帧率 {fps:.1f} FPS")


if __name__ == "__main__":
    real_time_waterfall()