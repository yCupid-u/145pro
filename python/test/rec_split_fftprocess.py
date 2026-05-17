import glob
import os
import numpy as np
from scipy.fftpack import fft, fftshift
from concurrent.futures import ProcessPoolExecutor
import time


def normalized(origin_signal):
    """消除直流分量并归一化"""
    y = origin_signal - np.mean(origin_signal)
    y = y / np.max(np.abs(y))
    return y


def time2fft(data_I, data_Q):
    """
    将IQ数据转为频谱数据

    Parameters
    ----------
    data_I : array_like
        IQ数据的I列
    data_Q : array_like
        IQ数据的Q列

    Returns
    -------
    mag : ndarray
        频谱数据，长度与I列或Q列的一样
    """
    # 直接使用numpy的复数创建，避免使用for循环和append
    data_complex = data_I + 1j * data_Q
    data_fft = fftshift(fft(data_complex))
    # 计算对数幅度谱
    abs_fft = np.abs(data_fft)
    max_val = np.max(abs_fft) if np.max(abs_fft) > 0 else 1  # 避免除以零
    mag = 20 * np.log10(abs_fft / max_val) - 60
    return np.round(mag, 2)


def process_segments_parallel(segments, saved_path, file_name, index, factor, down_length):
    """并行处理每段数据并下采样"""
    downsampled_data = []

    for seg_index, seg_data in enumerate(segments):
        seg_data = seg_data.reshape(-1)
        num_samples = len(seg_data)

        if num_samples < down_length * factor:
            print(f"Not enough data in segment {seg_index}. Skipping.")
            continue

        # 初始化下采样后的段
        downsampled_segments = np.zeros((factor, down_length))

        for i in range(down_length):
            for j in range(factor):
                if i * factor + j < num_samples:
                    downsampled_segments[j, i] = seg_data[i * factor + j]

        downsampled_data.append(downsampled_segments)

    # 将多个下采样的segments合并为一个大的数组
    downsampled_data = np.concatenate(downsampled_data, axis=0)
    return downsampled_data


def chunk_processor(chunk_I, chunk_Q, cut_len):
    """处理单个数据块"""
    # 归一化处理
    chunk_I = normalized(chunk_I)
    chunk_Q = normalized(chunk_Q)

    num_segments = len(chunk_I) // cut_len
    data = []

    for i in range(num_segments):
        fft_data = time2fft(
            chunk_I[i * cut_len: (i + 1) * cut_len],
            chunk_Q[i * cut_len: (i + 1) * cut_len]
        ).reshape(-1, 1, 10000)
        data.append(fft_data)

    return data if data else None


def process_file(path, saved_path, cut_len, factor, down_length, test_path):
    """处理每个IQ文件，采用分块读取方式"""
    start_time = time.time()
    cur_file_path, file_name = os.path.split(path)
    file_name, _ = file_name.rsplit('.', 1)

    # 修复同名文件覆盖bug：生成唯一的文件名
    # 从完整路径中提取相对路径信息，用于生成唯一文件名
    path_parts = path.replace('\\', '/').split('/')
    # 取文件路径的最后两层目录作为前缀，确保唯一性
    if len(path_parts) >= 3:
        unique_prefix = f"{path_parts[-3]}_{path_parts[-2]}"
    elif len(path_parts) >= 2:
        unique_prefix = path_parts[-2]
    else:
        unique_prefix = "default"

    # 生成唯一的文件名
    unique_file_name = f"{unique_prefix}_{file_name}"

    print(f"开始处理文件: {path}")
    print(f"生成唯一文件名: {unique_file_name}")

    file_size = os.path.getsize(path)
    print(f"文件大小: {file_size / (1024 ** 3):.2f} GB")

    # 分块大小 - 设置为较大的值以减少IO操作，但要确保不会耗尽内存
    # 每块大约处理500MB的数据(按float32计算，I和Q各占一半)
    chunk_size = 62500000  # 调整这个值以适应您的内存

    train_data = []
    test_data = []

    # 计算总块数, float32占4个字节
    total_chunks = file_size // (chunk_size * 2 * 4) + (1 if file_size % (chunk_size * 2 * 4) else 0)
    print(f"文件将被分为{total_chunks}个块处理")

    # 如果只有一个块，特殊处理以确保训练集和测试集都被创建
    if total_chunks == 1:
        print("文件只有一个块，将在块内分割训练/测试数据。")
        with open(path, 'rb') as f:
            chunk = np.fromfile(f, dtype='float32')
            if len(chunk) > 0:
                data_I = chunk[::2]
                data_Q = chunk[1::2]
                min_len = min(len(data_I), len(data_Q))
                usable_len = (min_len // cut_len) * cut_len
                if usable_len > 0:
                    data_I = data_I[:usable_len]
                    data_Q = data_Q[:usable_len]
                    result = chunk_processor(data_I, data_Q, cut_len)
                    if result:
                        num_segments = len(result)
                        split_point = int(num_segments * 0.9)
                        if split_point > 0:
                            train_data.extend(result[:split_point])
                            test_data.extend(result[split_point:])
                        else:  # 如果段太少，全部分配给训练
                            train_data.extend(result)
    else:
        # 分块读取并处理文件
        with open(path, 'rb') as f:
            chunk_index = 0
            while chunk_index < total_chunks:
                chunk = np.fromfile(f, dtype='float32', count=chunk_size * 2)
                if len(chunk) == 0:
                    break
                chunk_index += 1

                print(f"处理第 {chunk_index}/{total_chunks} 块... ({chunk_index / total_chunks * 100:.1f}%)")

                # 分离I和Q
                data_I = chunk[::2]
                data_Q = chunk[1::2]

                # 确保长度一致且为cut_len的整数倍
                min_len = min(len(data_I), len(data_Q))
                usable_len = (min_len // cut_len) * cut_len

                if usable_len == 0:
                    continue

                data_I = data_I[:usable_len]
                data_Q = data_Q[:usable_len]

                # 处理这一块 - 如果是最后10%的块，加入测试集
                if chunk_index > total_chunks * 0.9:
                    result = chunk_processor(data_I, data_Q, cut_len)
                    if result:
                        test_data.extend(result)
                else:
                    result = chunk_processor(data_I, data_Q, cut_len)
                    if result:
                        train_data.extend(result)

    # 保存处理后的数据 - 使用唯一文件名避免覆盖
    if train_data:
        train_array = np.concatenate(train_data, axis=0)
        np.save(os.path.join(saved_path, f'{unique_file_name}_train.npy'), train_array)
        print(f"训练数据形状: {train_array.shape}")

    if test_data:
        test_array = np.concatenate(test_data, axis=0)
        np.save(os.path.join(test_path, f'{unique_file_name}_test.npy'), test_array)
        print(f"测试数据形状: {test_array.shape}")

    elapsed_time = time.time() - start_time
    print(f"文件 {unique_file_name} 处理完成，用时 {elapsed_time:.2f} 秒")


def Serialrec(path, saved_path, sample_length, down_length, test_path):
    if not os.path.exists(saved_path):
        os.makedirs(saved_path)
        print(f"目录 {saved_path} 已创建")

    if not os.path.exists(test_path):
        os.makedirs(test_path)
        print(f"目录 {test_path} 已创建")

    # 计算 factor = sample_length / down_length
    factor = sample_length // down_length

    # 查找所有IQ文件
    iq_files = glob.glob(os.path.join(path, '**', '*.iq'), recursive=True)
    print(f"找到 {len(iq_files)} 个IQ文件")

    # 使用进程池处理文件
    with ProcessPoolExecutor(max_workers=os.cpu_count() - 1) as executor:
        futures = []
        for file_path in iq_files:
            futures.append(
                executor.submit(process_file, file_path, saved_path, sample_length, factor, down_length, test_path)
            )

        # 等待所有任务完成
        for future in futures:
            future.result()  # 这会捕获任何异常


if __name__ == '__main__':
    # 调用 Serialrec，指定路径和cut_len，并设定下采样因子和长度
    # Serialrec(r'/mnt/disk002/yqp_storage/原数据/250725/iq/com/0',
    #       r'/mnt/disk002/yqp_storage/处理过的文件/7-26iq分类/训练/0',
    #       sample_length=80000,
    #       down_length=10000,  # 我将这里改回10000，以便下采样有意义
    #       test_path=r'/mnt/disk002/yqp_storage/处理过的文件/7-26iq分类/测试/0')
    #
    # Serialrec(r'/mnt/disk002/yqp_storage/原数据/250725/iq/com/1',
    #           r'/mnt/disk002/yqp_storage/处理过的文件/7-26iq分类/训练/1',
    #           sample_length=80000,
    #           down_length=10000,  # 我将这里改回10000，以便下采样有意义
    #           test_path=r'/mnt/disk002/yqp_storage/处理过的文件/7-26iq分类/测试/1')
    #
    # Serialrec(r'/mnt/disk002/yqp_storage/原数据/250725/iq/com/2',
    #           r'/mnt/disk002/yqp_storage/处理过的文件/7-26iq分类/训练/2',
    #           sample_length=80000,
    #           down_length=10000,  # 我将这里改回10000，以便下采样有意义
    #           test_path=r'/mnt/disk002/yqp_storage/处理过的文件/7-26iq分类/测试/2')
    #
    # Serialrec(r'/mnt/disk002/yqp_storage/原数据/250725/iq/com/3',
    #           r'/mnt/disk002/yqp_storage/处理过的文件/7-26iq分类/训练/3',
    #           sample_length=80000,
    #           down_length=10000,  # 我将这里改回10000，以便下采样有意义
    #           test_path=r'/mnt/disk002/yqp_storage/处理过的文件/7-26iq分类/测试/3')
    # #
    # # 修正当前的 COM 目录调用（去掉多余空格）
    Serialrec(r'/mnt/disk002/yqp_storage/原数据/250813/COM',
              r'/mnt/disk002/yqp_storage/处理过的文件/8-14/训练/0',
              sample_length=80000,
              down_length=10000,
              test_path=r'/mnt/disk002/yqp_storage/处理过的文件/8-14/测试/0')

    # 处理 VGA 目录
    # Serialrec(r'/mnt/disk002/yqp_storage/原数据/250813/VGA',
    #           r'/mnt/disk002/yqp_storage/处理过的文件/8-14/训练/1',
    #           sample_length=80000,
    #           down_length=10000,
    #           test_path=r'/mnt/disk002/yqp_storage/处理过的文件/8-14/测试/1')

    # 处理 NET 目录
    # Serialrec(r'/mnt/disk002/yqp_storage/原数据/250813/NET',
    #           r'/mnt/disk002/yqp_storage/处理过的文件/8-14/训练/2',
    #           sample_length=80000,
    #           down_length=10000,
    #           test_path=r'/mnt/disk002/yqp_storage/处理过的文件/8-14/测试/2')


    # 处理 BFX 目录
    Serialrec(r'/mnt/disk002/yqp_storage/原数据/250813/BFX',
              r'/mnt/disk002/yqp_storage/处理过的文件/8-14/训练/3',
              sample_length=80000,
              down_length=10000,
              test_path=r'/mnt/disk002/yqp_storage/处理过的文件/8-14/测试3')

    # 处理 BFX 目录
    # Serialrec(r'D:\WorkSpace\145\projectPY\共享\中\iq_data\Capture_9600_20250813_144243',
    #           r'C:\Users\luda403\Desktop\8-13shuju实验\测试\0',
    #           sample_length=80000,
    #           down_length=10000,
    #           test_path=r'C:\Users\luda403\Desktop\8-13shuju实验\测试\1')
    # / mnt / disk002 / yqp_storage / 原数据 / 250813 / VGA /
    # / mnt / disk002 / yqp_storage / 原数据 / 250813 / NET /
    # / mnt / disk002 / yqp_storage / 原数据 / 250813 / COM /
    # / mnt / disk002 / yqp_storage / 原数据 / 250813 / BFX /




