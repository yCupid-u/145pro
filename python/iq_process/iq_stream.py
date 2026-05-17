# -*- coding: utf-8 -*-

# 该示例程序测试接收器IQ（同相正交）采集模式的吞吐量。
# DECIMATION参数用于对IQ数据流进行抽取，必须是2的幂次方。
# 应能看到采样率为50 MS/sec / DECIMATION（对于USB设备）和100 MS/s（对于网络设备）

from sm_api import *  # 导入与信号接收设备交互所需的API
import datetime  # 用于时间计算

IS_NETWORKED = True  # 设置为True以使用网络连接的设备，如SM200C；默认使用USB连接的设备

SAMPLES_PER_CAPTURE = 262144  # 每次捕获的样本数量
NUM_CAPTURES = 1000  # 捕获次数
DECIMATION = 1  # 解调系数，必须是2的幂次方，影响最终采样率
BANDWIDTH = (160.0e6 if IS_NETWORKED else 20.0e6) / DECIMATION  # 根据是否联网调整带宽


def stream_iq():
    """
    主函数，负责打开设备、配置参数、执行IQ数据流捕获，并打印统计信息。
    """
    handle = -1  # 初始化设备句柄为无效值

    # 打开设备并获取句柄
    if IS_NETWORKED:
        handle = sm_open_networked_device(SM200_ADDR_ANY, SM200_DEFAULT_ADDR, SM200_DEFAULT_PORT)["device"]
    else:
        handle = sm_open_device()["device"]

    # 配置设备参数
    sm_set_IQ_center_freq(handle, 10e9)  # 设置中心频率为10GHz
    sm_set_IQ_sample_rate(handle, DECIMATION)  # 设置解调系数
    sm_set_IQ_bandwidth(handle, SM_FALSE, BANDWIDTH)  # 设置带宽

    # 初始化设备为IQ模式
    sm_configure(handle, SM_MODE_IQ)

    # 开始IQ数据流捕获
    print("Streaming...")
    sample_count = 0  # 累计捕获样本数
    start_time = datetime.datetime.now()  # 记录开始时间
    for i in range(NUM_CAPTURES):
        iq_buf = sm_get_IQ(handle, SAMPLES_PER_CAPTURE, 0, SM_FALSE)["iq_buf"]  # 获取IQ数据
        sample_count += SAMPLES_PER_CAPTURE  # 更新累计样本数

    # 打印统计数据
    time_diff = (datetime.datetime.now() - start_time).total_seconds()  # 计算总耗时
    print(f"\nCaptured {sample_count} samples @ {sample_count / time_diff / 1e6} megasamples/sec")

    # 关闭设备连接
    sm_close_device(handle)


if __name__ == "__main__":
    stream_iq()  # 如果脚本作为主模块运行，则调用stream_iq函数开始捕获过程