# -*- coding: utf-8 -*-
from sm_api import *
import matplotlib.pyplot as plt
import seaborn as sns; sns.set()
import numpy as np
import matplotlib.animation as animation
import matplotlib
matplotlib.use('TkAgg')


def sweep_animation():
    # 打开设备
    handle = sm_open_networked_device(SM200_ADDR_ANY, SM200_DEFAULT_ADDR, SM200_DEFAULT_PORT)["device"]

    # 配置设备
    RBW = 10e3
    VBW = 10e3
    sweepTime = 0.001

    sm_set_sweep_speed(handle, SM_SWEEP_SPEED_AUTO)
    sm_set_sweep_center_span(handle, 50e6, 10e6)
    sm_set_ref_level(handle, 0.0)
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

    # 创建图形
    fig, ax = plt.subplots(figsize=(10, 6))
    line, = ax.plot([], [], lw=2)
    ax.set_xlabel('Frequency (Hz)')
    ax.set_ylabel('Magnitude')
    ax.set_title('Dynamic Sweep Plot')
    ax.set_xlim(actual_start_freq, actual_start_freq + sweep_size * bin_size)
    ax.set_ylim(-160, -20)  # 根据实际情况调整y轴范围

    def update(frame):
        # 获取扫描数据
        sweep = sm_get_sweep(handle)

        # 计算扫描数据的峰值
        peak_max = np.max(sweep["sweep_max"])
        peak_min = np.min(sweep["sweep_min"])

        # 计算每个频点的频率
        freqs = [actual_start_freq + i * bin_size for i in range(sweep_size)]

        line.set_data(freqs, sweep["sweep_max"])

        # 强制刷新图形
        fig.canvas.flush_events()   # 测试用

        return line,

    ani = animation.FuncAnimation(fig, update, frames=50, interval=200, blit=True)
    plt.show()

    # 关闭设备
    sm_close_device(handle)


if __name__ == "__main__":
    sweep_animation()