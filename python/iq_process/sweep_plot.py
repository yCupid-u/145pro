# -*- coding: utf-8 -*-

# 本示例配置接收器进行基本扫描，并绘制扫描结果。
# x 轴的频率值通过配置设备后返回的 start_freq 和 bin_size 计算得出。

from sm_api import *

import matplotlib.pyplot as plt

import seaborn as sns; sns.set() # 设置图形样式

def sweep():
    # 打开设备
    # handle = sm_open_device()["device"]
    handle = sm_open_networked_device(SM200_ADDR_ANY, SM200_DEFAULT_ADDR, SM200_DEFAULT_PORT)["device"]

    # 配置设备
    sm_set_sweep_speed(handle, SM_SWEEP_SPEED_AUTO)  # 设置扫描速度为自动
    sm_set_sweep_center_span(handle, 30e6, 60e6)  # 设置扫描中心频率为 1 GHz，跨度为 100 MHz     #cjj
    sm_set_ref_level(handle, -10.0)  # 设置参考电平为 -30 dBm      #cjj
    sm_set_sweep_coupling(handle, 10e3, 10e3, 0.001)  # 设置扫描耦合参数（RBW、VBW、扫描时间）
    sm_set_sweep_detector(handle, SM_DETECTOR_MIN_MAX, SM_VIDEO_LOG)  # 设置检测器为 MIN_MAX，视频模式为 LOG
    sm_set_sweep_scale(handle, SM_SCALE_LOG)  # 设置扫描刻度为对数刻度
    sm_set_sweep_window(handle, SM_WINDOW_FLAT_TOP)  # 设置窗口类型为平顶窗
    sm_set_sweep_spur_reject(handle, SM_FALSE)  # 关闭杂散抑制

    # 初始化设备为扫描模式
    sm_configure(handle, SM_MODE_SWEEPING)
    # 获取扫描参数
    query = sm_get_sweep_parameters(handle)
    actual_start_freq = query["actual_start_freq"]  # 实际起始频率
    bin_size = query["bin_size"]  # 每个频点的频率间隔
    sweep_size = query["sweep_size"]  # 扫描点数

    # 获取扫描数据
    sweep = sm_get_sweep(handle)

    # 计算扫描数据的峰值
    peak_max = -1000  # 初始化最大峰值
    peak_min = -1000  # 初始化最小峰值
    for i in range(sweep_size):
        if sweep["sweep_max"][i] > peak_max:
            peak_max = sweep["sweep_max"][i]  # 更新最大峰值
        if sweep["sweep_min"][i] > peak_min:
            peak_min = sweep["sweep_min"][i]  # 更新最小峰值

    # 如果最大值和最小值相等，设置 bp 为 0（未使用）
    if numpy.array_equal(sweep["sweep_max"], sweep["sweep_min"]):
        bp = 0

    # 关闭设备
    sm_close_device(handle)

    # 绘制扫描结果
    freqs = [actual_start_freq + i * bin_size for i in range(sweep_size)]  # 计算每个频点的频率
    plt.plot(freqs, sweep["sweep_max"])  # 绘制扫描最大值
    plt.show()  # 显示图形

if __name__ == "__main__":
    # 主程序入口，调用扫描函数
    sweep()