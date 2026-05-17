# -*- coding: utf-8 -*-

# 本示例连接到网络设备（例如 SM200C）并进行速度测试。

from sm_api import *


def speed_test():
    # 打开网络设备
    # SM200_ADDR_ANY: 允许连接到任何可用设备
    # SM200_DEFAULT_ADDR: 默认设备地址
    # SM200_DEFAULT_PORT: 默认端口
    handle = sm_open_networked_device(SM200_ADDR_ANY, SM200_DEFAULT_ADDR, SM200_DEFAULT_PORT)["device"]

    # 运行速度测试
    # 有时需要一些预热时间，因此循环 5 次
    for i in range(5):
        # 调用速度测试函数，获取每秒传输的字节数
        bytes_per_sec = sm_networked_speed_test(handle, 1)["bytes_per_second"]

    # 输出测试结果，将字节转换为比特并计算为 Gb/s
    print(f"\n速度: {bytes_per_sec * 8 / 1e9} Gb/s")


if __name__ == "__main__":
    # 主程序入口，调用速度测试函数
    speed_test()