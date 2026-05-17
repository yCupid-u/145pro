import numpy as np
from numpy import *
from pathlib import Path
from scipy.fftpack import fft, fftshift


def time2fft(data_I, data_Q):
    """将IQ数据转为频谱数据"""
    data_complex = []
    for i, q in zip(data_I, data_Q):
        data_complex.append(complex(i, q))
    data_fft = fftshift(fft(np.array(data_complex)))
    mag = 20 * log(abs(data_fft) + 1e-5) - 60
    return np.round(mag, 2)


def process_single_iq_file(file_path, dtype=np.float32):
    """处理单个IQ文件，返回中心频率幅值"""
    file_path = Path(file_path)
    if not file_path.exists():
        raise FileNotFoundError(f"文件不存在: {file_path}")

    # 读取二进制数据
    data = np.fromfile(file_path, dtype=dtype)

    # 分离I和Q通道
    data_I = data[::2]  # 偶数索引：I通道
    data_Q = data[1::2]  # 奇数索引：Q通道

    # 进行FFT变换
    fft_result = time2fft(data_I, data_Q)
    fft_len = len(fft_result)

    # 计算中心点索引（长度除以2）
    center_index = len(fft_result) // 2

    start_idx = max(0, center_index - 10000)  # 左边界：最小为0
    end_idx = min(fft_len - 1, center_index + 10000)  # 右边界：最大为最后一个索引

    range_data = fft_result[start_idx:end_idx + 1]  # +1确保包含右边界点
    max_mag = range_data.max()  # 直接获取范围内的最大值（单个数值，非数组）


    # 返回中心点的幅值
    # return float(fft_result[max_idx])
    return max_mag

def process_iq_folder(folder_path):
    """处理一个文件夹中的所有IQ文件，返回平均中心幅值"""
    folder = Path(folder_path)
    if not folder.is_dir():
        raise NotADirectoryError(f"不是有效的文件夹: {folder_path}")

    # 获取文件夹中所有的.iq文件
    iq_files = list(folder.glob("*.iq"))

    if not iq_files:
        print(f"警告: 文件夹 {folder.name} 中没有找到IQ文件")
        return None

    # 计算所有IQ文件的中心幅值并取平均
    magnitudes = []
    for file in iq_files:
        try:
            mag = process_single_iq_file(file)
            magnitudes.append(mag)
            print(f"处理完成: {file.name}，中心幅值: {mag:.2f}")
        except Exception as e:
            print(f"处理 {file.name} 时出错: {str(e)}")

    if not magnitudes:
        print(f"警告: 文件夹 {folder.name} 中没有成功处理的IQ文件")
        return None

    # 计算平均值
    avg_mag = np.mean(magnitudes)
    print(f"文件夹 {folder.name} 的平均中心幅值: {avg_mag:.2f} (共处理 {len(magnitudes)} 个文件)\n")
    return avg_mag


def process_multiple_folders(folder_list):
    """处理多个文件夹，返回每个文件夹的平均中心幅值并排序"""
    results = []

    for folder_path in folder_list:
        try:
            avg_mag = process_iq_folder(folder_path)
            if avg_mag is not None:
                folder = Path(folder_path)
                results.append((folder.name, avg_mag, folder_path))
        except Exception as e:
            print(f"处理文件夹 {folder_path} 时出错: {str(e)}")

    # 按平均幅值从大到小排序
    return sorted(results, key=lambda x: x[1], reverse=True)


def map_percentages(sorted_results):
    # 定义百分比映射规则
    percentage_map = {
        0: '0%',  # 最大的（第一个）
        1: '20%',  # 第二个
        2: '40%',  # 第三个
        3: '60%',  # 第四个
        4: '80%',
        5: '100%'# 第五个
    }

    # 为结果添加百分比
    mapped_results = []
    for index, (name, avg_mag, path) in enumerate(sorted_results):
        # 获取映射的百分比，如果超出前三个则使用默认值
        percentage = percentage_map.get(index)  # 超过三个的也默认为40%
        mapped_results.append((name, avg_mag, path, percentage))

    return mapped_results


if __name__ == "__main__":
    # 线缆类别文件夹路径列表（每个文件夹代表一类线缆）
    cable_folders = [
        r"D:\WorkSpace\145\projectPY\共享\中\iq_data\0%_1756715787801_WithNoise_20250901_163637",
        r"D:\WorkSpace\145\projectPY\共享\中\iq_data\20%_1756715663747_WithNoise_20250901_163433",
        r"D:\WorkSpace\145\projectPY\共享\中\iq_data\40%_1756715592103_WithNoise_20250901_163322",
        r"D:\WorkSpace\145\projectPY\共享\中\iq_data\60%_1756715507478_WithNoise_20250901_163157",
        r"D:\WorkSpace\145\projectPY\共享\中\iq_data\80%_1756715438119_WithNoise_20250901_163048",
        r"D:\WorkSpace\145\projectPY\共享\中\iq_data\100%_1756715215120_WithNoise_20250901_162705"

        # r"F:\831iq\831-100%_1756624817558_WithNoise_20250831_152027",
        # r"F:\831iq\831-80%_1756624863116_WithNoise_20250831_152113",
        # r"F:\831iq\831-60%_1756624916390_WithNoise_20250831_152206",
        # r"F:\831iq\831-40%_1756624956392_WithNoise_20250831_152246",
        # r"F:\831iq\831-20%_1756625005918_WithNoise_20250831_152336",
        # r"F:\831iq\831-0%_1756625072481_WithNoise_20250831_152442"
    ]

    # 处理并排序结果
    sorted_results = process_multiple_folders(cable_folders)

    # 映射百分比
    mapped_results = map_percentages(sorted_results)

    # 打印带百分比映射的结果
    print("\n===== 各类线缆平均中心幅值排序及百分比映射 =====")
    print(f"{'类别名称':<40} | {'平均中心幅值':<15} | {'百分比'}")
    print("-" * 130)
    for name, avg_mag, path, percentage in mapped_results:
        print(f"{name:<40} | {avg_mag:<15.2f} | {percentage}")
