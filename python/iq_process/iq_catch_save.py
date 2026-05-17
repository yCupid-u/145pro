# -*- coding: utf-8 -*-

# SM200C IQ数据采集、存储与分析示例
# 支持数据捕获、二进制存储、时域分析和频谱分析

import os
import datetime
import numpy as np
import matplotlib.pyplot as plt
from sm_api import *  # 导入设备API
from pathlib import Path

# 设备配置参数
IS_NETWORKED = True  # SM200C使用10GbE网络连接
DECIMATION = 1  # 抽取系数（2的幂次方）
SAMPLES_PER_CAPTURE = 131072  # 单次捕获样本数
NUM_CAPTURES = 2  # 总捕获次数
CENTER_FREQ = 50e6  # 中心频率10GHz
BASE_DIR = "../iq_data"  # 数据存储基准目录


def create_storage_directory():
    """创建数据存储目录并生成唯一文件名"""
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    dir_path = Path(BASE_DIR) / f"sm200c_iq_{timestamp}"
    dir_path.mkdir(parents=True, exist_ok=True)
    return dir_path


def save_iq_data(data_dir, iq_data, timestamp_ns, capture_idx):
    """
    保存IQ数据到二进制文件并记录元数据

    参数:
        data_dir: 存储目录
        iq_data: IQ数据数组
        timestamp_ns: 时间戳(纳秒)
        capture_idx: 捕获序号
    """
    # 生成文件名
    file_path = data_dir / f"iq_capture_{capture_idx:04d}.bin"

    # 保存二进制数据
    with open(file_path, 'wb') as f:
        iq_data.tofile(f)

    # 保存元数据
    meta_path = data_dir / f"iq_capture_{capture_idx:04d}.meta"
    with open(meta_path, 'w') as f:
        f.write(f"Capture Time: {datetime.datetime.fromtimestamp(timestamp_ns / 1e9)}\n")
        f.write(f"Center Frequency: {CENTER_FREQ / 1e9} GHz\n")
        f.write(f"Decimation: {DECIMATION}\n")
        f.write(f"Sample Count: {len(iq_data)}\n")
        f.write(f"Data Format: complex64\n")


def analyze_iq_data(iq_data, center_freq=CENTER_FREQ, sample_rate=160e6 / DECIMATION):
    """
    分析IQ数据并生成时域和频域特征

    参数:
        iq_data: 复数IQ数据
        center_freq: 中心频率(Hz)
        sample_rate: 采样率(Hz)

    返回:
        包含分析结果的字典
    """
    results = {}

    # 时域分析
    power = np.mean(np.abs(iq_data) ** 2)  # 平均功率
    results['power_dbm'] = 10 * np.log10(power) + 30  # 转换为dBm

    # 频域分析
    spectrum = np.fft.fftshift(np.fft.fft(iq_data))
    freq_bins = np.fft.fftshift(np.fft.fftfreq(len(iq_data), 1 / sample_rate)) + center_freq
    power_spectrum = 10 * np.log10(np.abs(spectrum) ** 2 / len(iq_data))

    results['freq_bins'] = freq_bins
    results['power_spectrum'] = power_spectrum
    results['peak_freq'] = freq_bins[np.argmax(power_spectrum)]

    return results


def visualize_iq_data(iq_data, analysis_results, data_dir, capture_idx):
    """
    可视化IQ数据的时域和频域特征

    参数:
        iq_data: 复数IQ数据
        analysis_results: 分析结果
        data_dir: 存储目录
        capture_idx: 捕获序号
    """
    plt.figure(figsize=(12, 8))

    # 时域图
    plt.subplot(2, 1, 1)
    plt.plot(np.abs(iq_data))
    plt.title(f'IQ Amplitude (Capture {capture_idx})')
    plt.xlabel('Sample')
    plt.ylabel('Amplitude')
    plt.grid(True)

    # 频谱图
    plt.subplot(2, 1, 2)
    plt.plot(analysis_results['freq_bins'] / 1e9, analysis_results['power_spectrum'])
    plt.title(f'Power Spectrum (Capture {capture_idx})')
    plt.xlabel('Frequency (GHz)')
    plt.ylabel('Power (dBm)')
    plt.grid(True)

    # 保存图像
    img_path = data_dir / f"iq_analysis_{capture_idx:04d}.png"
    plt.tight_layout()
    plt.savefig(img_path)
    plt.close()


def stream_and_process_iq():
    """主函数：数据流捕获、存储与分析"""
    handle = -1
    data_dir = create_storage_directory()

    print(f"数据将保存至: {data_dir}")
    print(f"配置: {NUM_CAPTURES}次捕获, 每次{SAMPLES_PER_CAPTURE}样本, 抽取系数{DECIMATION}")

    try:
        # 打开设备
        if IS_NETWORKED:
            status = sm_open_networked_device(
                SM_ADDR_ANY,
                SM_DEFAULT_ADDR,
                SM_DEFAULT_PORT
            )
            handle = status["device"]
        else:
            status = sm_open_device()
            handle = status["device"]

        # 设备配置
        sm_set_IQ_center_freq(handle, CENTER_FREQ)
        sm_set_IQ_sample_rate(handle, DECIMATION)
        sm_set_IQ_bandwidth(handle, SM_TRUE, (160.0e6 / DECIMATION) if IS_NETWORKED else (20.0e6 / DECIMATION))
        sm_configure(handle, SM_MODE_IQ)

        print("开始数据捕获与处理...")
        start_time = datetime.datetime.now()
        total_samples = 0

        # 存储所有捕获的统计数据
        all_stats = []

        for capture_idx in range(NUM_CAPTURES):
            # 获取IQ数据
            status = sm_get_IQ(
                handle,
                SAMPLES_PER_CAPTURE,
                SM_FALSE,
                SM_FALSE
            )

            # 获取原始数据缓冲区
            iq_data = status["iq_buf"]

            # 转换为复数数组
            iq_complex = np.frombuffer(iq_data, dtype=np.float32).view(np.complex64)

            # 获取时间戳
            timestamp_ns = status.get("nsSinceEpoch", datetime.datetime.now().timestamp() * 1e9)

            # 分析数据
            analysis = analyze_iq_data(iq_complex)
            all_stats.append(analysis)

            # 保存数据和可视化结果
            if capture_idx % 10 == 0:  # 每10次捕获保存一次可视化结果，节省时间
                visualize_iq_data(iq_complex, analysis, data_dir, capture_idx)

            save_iq_data(data_dir, iq_complex, timestamp_ns, capture_idx)

            total_samples += len(iq_complex)
            if (capture_idx + 1) % 100 == 0:
                print(f"已完成: {capture_idx + 1}/{NUM_CAPTURES}, 累计{total_samples / 1e6:.2f}M样本")

        # 保存总体统计数据
        stats_path = data_dir / "summary_stats.txt"
        with open(stats_path, 'w') as f:
            f.write(f"总捕获次数: {NUM_CAPTURES}\n")
            f.write(f"总样本数: {total_samples}\n")
            f.write(f"平均功率: {np.mean([s['power_dbm'] for s in all_stats]):.2f} dBm\n")
            f.write(
                f"频率范围: {CENTER_FREQ / 1e9 - 80 / DECIMATION:.2f} - {CENTER_FREQ / 1e9 + 80 / DECIMATION:.2f} GHz\n")

        # 统计性能
        end_time = datetime.datetime.now()
        elapsed = (end_time - start_time).total_seconds()
        throughput = total_samples / elapsed / 1e6  # MS/s

        print(f"\n处理完成!")
        print(f"总样本数: {total_samples}")
        print(f"总耗时: {elapsed:.2f}秒")
        print(f"吞吐量: {throughput:.2f} MS/s")
        print(f"数据存储路径: {data_dir}")

    except Exception as e:
        print(f"错误: {str(e)}")
    finally:
        # 确保设备关闭
        if handle != -1:
            sm_close_device(handle)
        print("程序执行完毕")


if __name__ == "__main__":
    stream_and_process_iq()  # 启动数据捕获、存储与分析流程