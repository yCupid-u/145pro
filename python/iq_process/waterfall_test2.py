# -*- coding: utf-8 -*-
from sm_api import *
from scipy.signal import get_window
import matplotlib.pyplot as plt
import numpy as np
import matplotlib

matplotlib.use('TkAgg')

#   colorbar可能会出现两次， 记得修改


def real_time_waterfall():
    # 打开设备
    handle = sm_open_networked_device(SM200_ADDR_ANY, SM200_DEFAULT_ADDR, SM200_DEFAULT_PORT)["device"]

    # 配置参数
    center_freq = 30e6  # 中心频率30MHz
    sm_set_IQ_center_freq(handle, center_freq)
    sm_set_IQ_sample_rate(handle, 64)  # 解调系数64
    bandwidth = 5e6  # 带宽5MHz
    sm_set_IQ_bandwidth(handle, SM_TRUE, bandwidth)
    sm_configure(handle, SM_MODE_IQ)

    # 设置FFT参数
    fft_size = 16384
    sample_rate = 2 * bandwidth  # 10MS/s

    # 生成频率轴（映射到实际射频频率）
    freq = np.fft.fftshift(np.fft.fftfreq(fft_size, 1 / sample_rate)) + center_freq
    freq_mhz = freq / 1e6  # 转换为MHz

    # 创建图形
    plt.ion()
    fig, ax = plt.subplots(figsize=(10, 6))
    num_frames = 50  # 显示的帧数，可根据需要调整
    waterfall_data = np.zeros((num_frames, fft_size))  # 调整数据存储维度，时间在前，频率在后

    ax.set_title(f"waterfall (Center Freq: {center_freq / 1e6}MHz, BW: {bandwidth / 1e6}MHz)")
    ax.set_xlabel("Frequency (MHz)")
    ax.set_ylabel("Time (Frames)")
    ax.grid(True)

    try:
        frame_index = 0
        first_frame = True
        min_mag = 0
        max_mag = 0
        flag = 0;
        while True:
            # 获取IQ数据
            iq_data = sm_get_IQ(handle, fft_size, 0, SM_TRUE)["iq_buf"]

            # 计算FFT（加窗）
            window = get_window('hamming', len(iq_data))
            window /= np.sum(window)  # 归一化
            iq_fft = np.fft.fftshift(np.fft.fft(iq_data * window))

            # 转换为dBm
            spectrum = 10 * np.log10(np.abs(iq_fft) ** 2)

            # 更新瀑布图数据
            waterfall_data[frame_index, :] = spectrum  # 按时间维度更新数据

            if first_frame:
                min_mag = np.min(spectrum)
                max_mag = np.max(spectrum)
                first_frame = False
            else:
                min_mag = min(min_mag, np.min(spectrum))
                max_mag = max(max_mag, np.max(spectrum))

            if flag == 0:
                # 首次绘制图像
                im = ax.imshow(waterfall_data, cmap='jet', aspect='auto',
                               extent=[freq_mhz[0], freq_mhz[-1], 0, num_frames], origin='lower',  # 调整extent顺序
                               vmin=min_mag, vmax=max_mag)
                cbar = plt.colorbar(im, label='Magnitude (dBm)')
                flag = 1
            else:
                # 更新图像数据
                im.set_data(waterfall_data)
                im.set_clim(min_mag, max_mag)
                # cbar.set_clim(min_mag, max_mag)

            frame_index = (frame_index + 1) % num_frames
            # frame_index = frame_index + 1   # colorbar修改？


            fig.canvas.draw()
            fig.canvas.flush_events()

            plt.pause(0.1)  # 控制刷新率

    finally:
        sm_close_device(handle)
        plt.ioff()
        plt.close()


if __name__ == "__main__":
    real_time_waterfall()