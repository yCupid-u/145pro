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


def time2fft(data_I, data_Q, fft_size):
    """将IQ数据转为频谱数据"""
    min_len = min(len(data_I), len(data_Q), fft_size)
    data_complex = np.array([complex(i, q) for i, q in zip(data_I[:min_len], data_Q[:min_len])])

    window = get_window('hamming', min_len)
    window /= np.sum(window)
    iq_fft = fftshift(fft(data_complex * window, fft_size))

    mag = 20 * log(np.abs(iq_fft) + 1e-5) - 100
    return np.round(mag, 2)


def real_time_waterfall():
    # 设备参数
    center_freq = 95e6  # 中心频率
    bandwidth = 10e6  # 带宽
    fft_size = 1024  # FFT大小

    # 打开设备
    handle = sm_open_networked_device(SM200_ADDR_ANY, SM200_DEFAULT_ADDR, SM200_DEFAULT_PORT)["device"]

    # 配置设备为IQ模式
    sm_set_IQ(handle, center_freq, bandwidth, fft_size, SM_TRUE)
    sm_configure(handle, SM_MODE_IQ)

    # 计算频率轴
    freq_mhz = np.linspace(center_freq - bandwidth / 2, center_freq + bandwidth / 2, fft_size) / 1e6

    # 初始化图形
    plt.ion()
    fig, ax = plt.subplots(figsize=(12, 8))
    num_frames = 50
    waterfall_data = np.zeros((num_frames, fft_size))

    ax.set_title(f"Real-time Waterfall (Center Freq: {center_freq / 1e6}MHz, BW: {bandwidth / 1e6}MHz)", fontsize=12)
    ax.set_xlabel("Frequency (MHz)", fontsize=10)
    ax.set_ylabel("Time (Frames)", fontsize=10)
    ax.grid(True)

    try:
        frame_count = 0
        min_mag, max_mag = 0, 0
        im = None
        start_time = time.time()

        while True:
            # 获取IQ数据
            iq_data = sm_get_IQ(handle, fft_size, 0, SM_TRUE)["iq_buf"]
            data_I, data_Q = iq_data[::2], iq_data[1::2]
            spectrum = time2fft(data_I, data_Q, fft_size)

            # 更新瀑布图数据
            waterfall_data = np.roll(waterfall_data, -1, axis=0)
            waterfall_data[-1, :] = spectrum

            # 更新幅度范围
            current_min, current_max = np.min(spectrum), np.max(spectrum)
            min_mag = min(min_mag, current_min) if frame_count > 0 else current_min
            max_mag = max(max_mag, current_max) if frame_count > 0 else current_max

            # 计算并显示实时帧率
            frame_count += 1
            elapsed_time = time.time() - start_time
            fps = frame_count / elapsed_time if elapsed_time > 0 else 0

            # 实时状态显示
            status_msg = (f"Frame: {frame_count} | "
                          f"FPS: {fps:.1f} | "
                          f"Range: [{current_min:.1f}, {current_max:.1f}] dBm | "
                          f"Total: {elapsed_time:.1f}s")
            print(status_msg, end='\r')
            sys.stdout.flush()

            # 更新图像
            if im is None:
                im = ax.imshow(waterfall_data, cmap='jet', aspect='auto',
                               extent=[freq_mhz[0], freq_mhz[-1], 0, num_frames],
                               origin='lower', vmin=min_mag, vmax=max_mag)
                cbar = fig.colorbar(im, ax=ax, label='Magnitude (dBm)')
                cbar.ax.tick_params(labelsize=8)
            else:
                im.set_data(waterfall_data)
                im.set_clim(min_mag, max_mag)

            fig.canvas.draw_idle()
            fig.canvas.flush_events()
            plt.pause(0.001)

    except KeyboardInterrupt:
        print("\n用户中断采集...")
    finally:
        sm_close_device(handle)
        plt.ioff()
        plt.close()
        print(f"设备已关闭，共处理 {frame_count} 帧，平均帧率 {fps:.1f} FPS")


if __name__ == "__main__":
    real_time_waterfall()