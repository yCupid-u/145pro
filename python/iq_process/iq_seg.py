# -*- coding: utf-8 -*-

# 仅适用于 SM200B。
# 此示例展示了如何使用 SM200B 的 160MHz I/Q 捕获功能，设置一次外部触发的 I/Q 捕获。

from sm_api import *

def iq_seg():
    # I/Q 样本数量
    # 预触发样本数量
    PRETRIGGER_LEN = 16384
    # 后触发样本数量
    POSTTRIGGER_LEN = 16384
    # 总捕获样本数量，为预触发和后触发样本数量之和
    CAPTURE_LEN = PRETRIGGER_LEN + POSTTRIGGER_LEN

    # 打开设备并获取设备句柄
    # handle = sm_open_device()["device"]
    handle = sm_open_networked_device(SM200_ADDR_ANY, SM200_DEFAULT_ADDR, SM200_DEFAULT_PORT)["device"]

    # 设置参考电平为 0.0
    sm_set_ref_level(handle, 0.0)

    # 设置 I/Q 数据类型为 32 位浮点复数
    sm_set_IQ_data_type(handle, SM_DATA_TYPE_32_FC)
    # 设置 I/Q 中心频率为 2.45GHz
    sm_set_IQ_center_freq(handle, 50e6)
    # 设置上升沿外部触发
    sm_set_seg_IQ_ext_trigger(handle, SM_TRIGGER_EDGE_RISING)
    # 设置单次分段捕获，外部触发位置在 50%处（即触发前后样本数量相等）
    # 超时时间设置为 2 秒
    sm_set_seg_IQ_segment_count(handle, 1)
    sm_set_seg_IQ_segment(handle, 0, SM_TRIGGER_TYPE_EXT, PRETRIGGER_LEN, POSTTRIGGER_LEN, 2.0)

    # 配置设备为分段 I/Q 捕获模式
    sm_configure(handle, SM_MODE_IQ_SEGMENTED_CAPTURE)

    # 开始测量，此时 SM200B 开始等待外部触发
    sm_seg_IQ_capture_start(handle, 0)

    # 如有必要，通知其他设备进行传输或触发

    # 阻塞直到捕获完成
    sm_seg_IQ_capture_wait(handle, 0)
    # 检查捕获是否超时
    timed_out = sm_seg_IQ_capture_timeout(handle, 0, 0)["timed_out"]
    # 读取时间戳（自纪元以来的纳秒数）
    ns_since_epoch = sm_seg_IQ_capture_time(handle, 0, 0)["ns_since_epoch"]
    # 读取 I/Q 数据
    iq = sm_seg_IQ_capture_read(handle, 0, 0, 0, CAPTURE_LEN)["iq"]
    # 完成数据传输
    sm_seg_IQ_capture_finish(handle, 0)

    # 中止当前操作
    sm_abort(handle)
    # 关闭设备
    sm_close_device(handle)

if __name__ == "__main__":
    # 调用 iq_seg 函数开始执行 I/Q 捕获操作
    iq_seg()