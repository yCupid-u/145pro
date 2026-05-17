# -*- coding: utf-8 -*-
from sm_api import *
import matplotlib.pyplot as plt
import seaborn as sns
sns.set()
import numpy as np
import matplotlib.animation as animation
import matplotlib

matplotlib.use('TkAgg')


def waterfall_animation():
    # 打开设备
    handle = sm_open_networked_device(SM200_ADDR_ANY, SM200_DEFAULT_ADDR, SM200_DEFAULT_PORT)["device"]

    # 配置设备
    RBW = 10e3
    VBW = 10e3
    sweepTime = 0.001

    sm_set_sweep_speed(handle, SM_SWEEP_SPEED_AUTO)
    sm_set_sweep_center_span(handle, 95e6, 10e6)
    sm_set_ref_level(handle, -20.0) # 参考电平
    sm_set_sweep_coupling(handle, RBW, VBW, sweepTime)
    sm_set_sweep_detector(handle, SM_DETECTOR_MIN_MAX, SM_VIDEO_LOG)
    sm_set_sweep_scale(handle, SM_SCALE_LOG)
    sm_set_sweep_window(handle, SM_WINDOW_FLAT_TOP)
    sm_set_sweep_spur_reject(handle, SM_FALSE)

    # 初始化设备为扫描模式
    sm_configure(handle, SM_MODE_SWEEPING)

    # 获取扫描参数
    query = sm_get_sweep_parameters(handle)
    actual_start_freq = query["actual_start_freq"]
    bin_size = query["bin_size"]
    sweep_size = query["sweep_size"]

    # 创建瀑布图数据结构
    history_length = 50  # 保留的历史扫描次数
    waterfall_data = np.zeros((history_length, sweep_size)) - 120  # 初始化为最小值

    # 创建图形
    fig, ax = plt.subplots(figsize=(10, 6))
    freqs = [actual_start_freq + i * bin_size for i in range(sweep_size)]

    # 转换为MHz显示
    freqs_mhz = np.array(freqs) / 1e6

    # 创建瀑布图
    img = ax.imshow(waterfall_data,
                    aspect='auto',
                    extent=[freqs_mhz[0], freqs_mhz[-1], 0, history_length],
                    cmap='jet',
                    vmin=-160, vmax=-20)

    ax.set_xlabel('Frequency (MHz)')
    ax.set_ylabel('Time (scans)')
    ax.set_title('Real-time Spectrum Waterfall')

    # 添加颜色条
    cbar = fig.colorbar(img, ax=ax)
    cbar.set_label('Power (dBm)')

    def update(frame):
        # 获取扫描数据
        sweep = sm_get_sweep(handle)

        # 更新瀑布数据 (滚动更新)
        waterfall_data[:-1, :] = waterfall_data[1:, :]  # 向上滚动
        waterfall_data[-1, :] = sweep["sweep_max"]  # 添加最新数据

        # 更新图像
        img.set_array(waterfall_data)

        # 强制刷新图形
        fig.canvas.flush_events()

        return img,

    # 设置动画
    ani = animation.FuncAnimation(fig, update, frames=1000, interval=200, blit=True)
    plt.tight_layout()
    plt.show()

    # 关闭设备
    sm_close_device(handle)


if __name__ == "__main__":
    waterfall_animation()