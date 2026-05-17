import argparse
import glob
import os
import random
from collections import Counter
from datetime import datetime
from io import BytesIO

import numpy as np
from matplotlib import pyplot as plt
from torch import nn
import torch.nn.functional as F
import torch
from scipy.fftpack import fft, fftshift
plt.rcParams['font.sans-serif'] = ['SimHei']  # 显示中文
plt.rcParams['axes.unicode_minus'] = False  # 正常显示负号

# 串口七分类代码
# SELayer class
class SELayer(nn.Module):
    def __init__(self, channel, reduction=2):
        super(SELayer, self).__init__()
        self.avg_pool = nn.AdaptiveAvgPool1d(1)
        self.fc = nn.Sequential(
            nn.Linear(channel, channel // reduction, bias=False),
            nn.ReLU(inplace=True),
            nn.Linear(channel // reduction, channel, bias=False),
            nn.Sigmoid()
        )

    def forward(self, x):
        b, c, _ = x.size()
        y = self.avg_pool(x).view(b, c)
        y = self.fc(y).view(b, c, 1)
        return x * y.expand_as(x)

class SM(nn.Module):
    def __init__(self):
        super(SM, self).__init__()
        self.conv1 = nn.Conv1d(in_channels=1, out_channels=8, kernel_size=3, stride=1)
        self.pool1 = nn.MaxPool1d(kernel_size=3, stride=2, padding=1)
        self.se1 = SELayer(8)
        self.conv2 = nn.Conv1d(in_channels=8, out_channels=16, kernel_size=5, stride=1)
        self.pool2 = nn.MaxPool1d(kernel_size=3, stride=2, padding=1)
        self.conv3 = nn.Conv1d(in_channels=16, out_channels=32, kernel_size=7, stride=1)
        self.pool3 = nn.MaxPool1d(kernel_size=3, stride=2, padding=1)
        self.conv4 = nn.Conv1d(in_channels=32, out_channels=64, kernel_size=9, stride=1)
        self.pool4 = nn.MaxPool1d(kernel_size=3, stride=2, padding=1)
        self.se4 = SELayer(64)
        # self.dlc = DL_CONV(64,64,3,1,1)
        self.flatten = nn.Flatten()
        self.fc1 = nn.Linear(39616, 128)
        # self.fc1 = nn.Linear(1, 319616)
        # self.fc1 = nn.Linear(319616,128)
        self.dropout = nn.Dropout(0.1)
        self.fc2 = nn.Linear(128, 5)    # cjj

    def forward(self, x):
        b, c, l = x.shape
        x = x.reshape(b, 1, l)
        x = F.relu(self.conv1(x))
        x = self.pool1(x)
        x = self.se1(x)
        x = F.relu(self.conv2(x))
        x = self.pool2(x)
        x = F.relu(self.conv3(x))
        x = self.pool3(x)
        x = F.relu(self.conv4(x))
        x = self.pool4(x)
        x = self.se4(x)
        # x = self.dlc(x)
        x = self.flatten(x)
        # print(x.shape)
        x = F.relu(self.fc1(x))
        x = self.dropout(x)
        x = self.fc2(x)
        return x

class BM(nn.Module):
    def __init__(self):
        super(BM, self).__init__()
        self.conv1 = nn.Conv1d(in_channels=1, out_channels=8, kernel_size=3, stride=1)
        self.pool1 = nn.MaxPool1d(kernel_size=3, stride=2, padding=1)
        self.se1 = SELayer(8)
        self.conv2 = nn.Conv1d(in_channels=8, out_channels=16, kernel_size=5, stride=1)
        self.pool2 = nn.MaxPool1d(kernel_size=3, stride=2, padding=1)
        self.conv3 = nn.Conv1d(in_channels=16, out_channels=32, kernel_size=7, stride=1)
        self.pool3 = nn.MaxPool1d(kernel_size=3, stride=2, padding=1)
        self.conv4 = nn.Conv1d(in_channels=32, out_channels=64, kernel_size=9, stride=1)
        self.pool4 = nn.MaxPool1d(kernel_size=3, stride=2, padding=1)
        self.se4 = SELayer(64)
        # self.dlc = DL_CONV(64,64,3,1,1)
        self.flatten = nn.Flatten()
        # self.fc1 = nn.Linear(399616, 128)
        self.fc1 = nn.Linear(39616, 128)
        self.dropout = nn.Dropout(0.1)
        self.fc2 = nn.Linear(128, 2)

    def forward(self, x):
        b, c, l = x.shape
        x = x.reshape(b, 1, l)
        x = F.relu(self.conv1(x))
        x = self.pool1(x)
        x = self.se1(x)
        x = F.relu(self.conv2(x))
        x = self.pool2(x)
        x = F.relu(self.conv3(x))
        x = self.pool3(x)
        x = F.relu(self.conv4(x))
        x = self.pool4(x)
        x = self.se4(x)
        # x = self.dlc(x)
        x = self.flatten(x)
        # print(x.shape)
        x = F.relu(self.fc1(x))
        x = self.dropout(x)
        x = self.fc2(x)
        return x

class SELayer(nn.Module):
    def __init__(self, channel, reduction=2):
        super(SELayer, self).__init__()
        self.avg_pool = nn.AdaptiveAvgPool1d(1)
        self.fc = nn.Sequential(
            nn.Linear(channel, channel // reduction, bias=False),
            nn.ReLU(inplace=True),
            nn.Linear(channel // reduction, channel, bias=False),
            nn.Sigmoid()
        )

    def forward(self, x):
        b, c, _ = x.size()
        y = self.avg_pool(x).view(b, c)
        y = self.fc(y).view(b, c, 1)
        return x * y.expand_as(x)

# Model class
class Model(nn.Module):
    def __init__(self):
        super(Model, self).__init__()
        self.conv1 = nn.Conv1d(in_channels=1, out_channels=8, kernel_size=3, stride=1)
        self.pool1 = nn.MaxPool1d(kernel_size=3, stride=2, padding=1)
        self.se1 = SELayer(8)
        self.conv2 = nn.Conv1d(in_channels=8, out_channels=16, kernel_size=5, stride=1)
        self.pool2 = nn.MaxPool1d(kernel_size=3, stride=2, padding=1)
        self.conv3 = nn.Conv1d(in_channels=16, out_channels=32, kernel_size=7, stride=1)
        self.pool3 = nn.MaxPool1d(kernel_size=3, stride=2, padding=1)
        self.conv4 = nn.Conv1d(in_channels=32, out_channels=64, kernel_size=9, stride=1)
        self.pool4 = nn.MaxPool1d(kernel_size=3, stride=2, padding=1)
        self.se4 = SELayer(64)
        # self.dlc = DL_CONV(64,64,3,1,1)
        self.flatten = nn.Flatten()
        self.fc1 = nn.Linear(39616, 128)
        # self.fc1 = nn.Linear(399616, 128)
        self.dropout = nn.Dropout(0.3)      # cjj
        self.fc2 = nn.Linear(128, 7)        # cjj

    def forward(self, x):
        b, c, l = x.shape
        x = x.reshape(b, 1, l)
        x = F.relu(self.conv1(x))
        x = self.pool1(x)
        x = self.se1(x)
        x = F.relu(self.conv2(x))
        x = self.pool2(x)
        x = F.relu(self.conv3(x))
        x = self.pool3(x)
        x = F.relu(self.conv4(x))
        x = self.pool4(x)
        x = self.se4(x)
        # x = self.dlc(x)
        x = self.flatten(x)
        # print(x.shape)
        x = F.relu(self.fc1(x))
        x = self.dropout(x)
        x = self.fc2(x)
        return x
def process_segments(segments, factor, down_length):
    """处理每段数据并下采样，并随机选择一个下采样段保存并返回"""
    num_samples = len(segments)

    # 初始化下采样后的段
    downsampled_segments = np.zeros((factor, down_length))

    for i in range(down_length):
        for j in range(factor):
            if i * factor + j < num_samples:
                downsampled_segments[j, i] = segments[i * factor + j]

    # 随机选择一个下采样段
    # random_index = random.choice(range(factor))
    # selected_segment = downsampled_segments[random_index]
    # 合并所有 segments 数据，创建一个大的数组，维度是 (b, l, 2)
    batch_data = np.concatenate(downsampled_segments, axis=0)
    return batch_data    # 返回选中的段



# def process_segments(segments, factor, down_length):
#     # cjj
#     num_samples = len(segments)
#     # 强制截断/填充到目标长度（factor*down_length）
#     target_total_length = factor * down_length
#     if num_samples < target_total_length:
#         segments = np.pad(segments, (0, target_total_length - num_samples), mode='constant')
#     else:
#         segments = segments[:target_total_length]
#     # 下采样逻辑
#     downsampled_segments = np.zeros((factor, down_length))
#     for i in range(down_length):
#         for j in range(factor):
#             downsampled_segments[j, i] = segments[i * factor + j]
#     batch_data = np.concatenate(downsampled_segments, axis=0)
#     return batch_data

# def normalized(origin_signal):
#     """消除直流分量并归一化"""
#     y = origin_signal - np.mean(origin_signal)
#     y = y / np.max(np.abs(y))
#     return y

def normalized(origin_signal):
    """强制标准化（核心修复）: 使用Z-score标准化代替简单归一化"""
    # cjj
    if len(origin_signal) > 0:
        mean = np.mean(origin_signal)
        std = np.std(origin_signal)
        if std < 1e-6:  # 避免恒值信号导致除零
            std = 1e-6
        return (origin_signal - mean) / std  # 标准化后均值≈0，标准差≈1
    return origin_signal  # 如果信号为空，直接返回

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
    data_complex = []
    for i, q in zip(data_I, data_Q):
        data_complex.append(complex(i, q))
    data_fft = fftshift(fft(np.array(data_complex)))
    mag = 20 * np.log10(abs(data_fft) / max(abs(data_fft))) - 60
    return np.round(mag, 2)

# def time2fft(data_I, data_Q):
#     # cjj
#     data_complex = data_I + 1j * data_Q  # 简化复数生成
#     data_fft = fftshift(fft(data_complex))
#     mag = 20 * np.log10(abs(data_fft) / np.max(abs(data_fft))) - 60  # 与训练数据一致
#     return np.round(mag, 2)


def time_plot(data, fs, fig_name, ax, show_time=True, title_position='top', is_mapped=False):
    """绘制时域图，支持结果映射、显示背景方格，并在显示时支持缩放"""
    data_len = len(data)
    data_time = data_len / fs * 1000  # 转换为毫秒
    x_list = np.linspace(0, data_time, data_len)

    # 如果是标记结果，绘制 0 到 6 的波形，但只显示映射的刻度
    if is_mapped:
        # 保持波形数据 0 到 6 不变
        ax.plot(x_list, data)

        # 设置Y轴的刻度标签，仅显示速率对应的标签 cjj
        mapping = {
            0: 9600,
            1: 14400,
            2: 19200,
            3: 38400,
            4: 56000,
            5: 57600,
            6: 115200,
            -1: "其他类"
        }

        # mapping = {
        #     0: '图片',
        #     1: '音频',
        #     -1: "其他类"
        # }

        ax.set_yticks(list(mapping.keys()))  # 设置 0 到 6 的刻度
        ax.set_yticklabels([mapping[i] for i in mapping.keys()])  # 显示速率的标签
        # 添加Y轴标签：波特率
        ax.set_ylabel('波特率', fontsize=12)
    else:
        # 如果是原始信号，正常绘制
        ax.plot(x_list, data)

    # 显示背景方格
    ax.grid(True)

    # 设置图的标题位置
    if title_position == 'top':
        ax.set_title(fig_name, fontsize=14, pad=20)  # 标题在上方，留出一点空隙
    elif title_position == 'bottom':
        ax.set_title(fig_name, fontsize=14, pad=20, loc='center', y=-0.2)  # 标题在下方

    # 如果是最后一个图，显示时间轴，否则隐藏
    if show_time:
        ax.set_xlabel('时间(ms)', fontsize=12)
    else:
        ax.set_xticklabels([])  # 隐藏 X 轴标签

    data_min = np.min(data)
    data_max = np.max(data)
    edge = (data_max - data_min) * 0.2
    ax.set_ylim([data_min - edge, data_max + edge])
    ax.set_xlim([0, data_time])

    # 设置缩放功能
    plt.subplots_adjust(left=0.1, right=0.9, top=0.9, bottom=0.1)

def enhanced_normalized(origin_signal):
    """增强的归一化处理，包含滤波"""
    y = origin_signal - np.mean(origin_signal)

    # 简单的滑动平均滤波
    window_size = 5
    if len(y) > window_size:
        y = np.convolve(y, np.ones(window_size) / window_size, mode='same')

    y = y / np.max(np.abs(y))
    return y

# def doSerialModel_single_file(path, model, max_slices=1000):
#     """处理单个 IQ 文件，返回信号和最终分类结果"""
#     try:
#         sample_length = 80000
#         down_length = 10000
#         factor = int(sample_length / down_length)
#         classifications = []
#
#         # 读取IQ数据并分离I/Q
#         data = np.fromfile(path, dtype='float32')
#
#         data = data[:int(len(data)*0.1)]
#
#         # data_I = normalized(data[::2])
#         # data_Q = normalized(data[1::2])
#
#         data_I = enhanced_normalized(data[::2])
#         data_Q = enhanced_normalized(data[1::2])
#
#         num_segments = len(data_I) // sample_length
#
#         # 随机选择 max_slices 个 slice 进行处理
#         selected_segments = random.sample(range(num_segments), min(max_slices, num_segments))  # 随机选择片段
#
#         for i in selected_segments:
#             fft_data = time2fft(data_I[i * sample_length: (i + 1) * sample_length],
#                                 data_Q[i * sample_length: (i + 1) * sample_length])
#             fft_data = process_segments(fft_data, factor, down_length).reshape(-1, 1, 10000)
#             for fd in fft_data:
#                 with torch.no_grad():
#                     fd = fd.reshape(1, 1, -1)
#                     prediction = model(torch.from_numpy(fd).to(dtype=torch.float32))
#                     probabilities = F.softmax(prediction, dim=1)
#                     predicted_class = probabilities.argmax(dim=1).item()
#                     max = probabilities.max()
#                     if probabilities.max() >= 0.8:  # 只考虑概率大于 0.9 的预测结果
#                         classifications.append(predicted_class)
#                     else:
#                         classifications.append(-1)
#
#         # 最终结果取决于 slice 分类结果的众数
#         if classifications:
#             final_class = Counter(classifications).most_common(1)[0][0]
#         else:
#             final_class = -1  # 如果没有可靠的分类结果
#         return data_I, final_class  # 返回信号和最终分类结果
#
#     except Exception as e:
#         print(f"Error processing request: {e}")
#         return None, None


# 4. 修复doSerialModel_single_file（添加频谱标准化）

def doSerialModel_single_file(path, model, max_slices=1000):
  # cjj
    try:
        sample_length = 80000  # 8*10000（与down_length=10000匹配）
        down_length = 10000
        factor = int(sample_length / down_length)
        classifications = []

        # 读取IQ数据（保留完整数据，避免截断有效信号）
        data = np.fromfile(path, dtype='float32')
        # data = data[:int(len(data)*0.1)]  # 注释：避免截断有效信号

        # 分离I/Q并标准化（正确）
        data_I = normalized(data[::2])
        data_Q = normalized(data[1::2])

        # data_I = enhanced_normalized(data[::2])
        # data_Q = enhanced_normalized(data[1::2])

        num_segments = len(data_I) // sample_length
        if num_segments == 0:
            print(f"文件{path}数据量不足，跳过")
            return None, None

        # 随机选择片段（合理）
        selected_segments = random.sample(range(num_segments), min(max_slices, num_segments))

        for i in selected_segments:
            # 计算FFT频谱
            fft_data = time2fft(
                data_I[i * sample_length: (i + 1) * sample_length],
                data_Q[i * sample_length: (i + 1) * sample_length]
            )
            # 新增：对频谱做标准化（与训练数据一致）
            fft_mean = np.mean(fft_data)
            fft_std = np.std(fft_data)
            if fft_std < 1e-6:
                fft_std = 1e-6
            fft_data = (fft_data - fft_mean) / fft_std  # 关键：与训练数据的频谱标准化对齐

            # 下采样并处理
            fft_data = process_segments(fft_data, factor, down_length).reshape(-1, 1, 10000)
            for fd in fft_data:
                with torch.no_grad():
                    fd = fd.reshape(1, 1, -1)  # 确保输入维度为(1,1,10000)
                    prediction = model(torch.from_numpy(fd).float())
                    probabilities = F.softmax(prediction, dim=1)
                    predicted_class = probabilities.argmax(dim=1).item()

                    max = probabilities.max()
                    # 降低阈值，避免过度过滤
                    if probabilities.max() >= 0.9:
                        classifications.append(predicted_class)
                    else:
                        classifications.append(-1)

        # 计算最终分类结果
        if classifications:
            final_class = Counter(classifications).most_common(1)[0][0]
        else:
            final_class = -1
        return data_I, final_class
    except Exception as e:
        print(f"处理错误: {e}")
        return None, None


# 定义示例路径


def generate_unique_filename(output_dir, base_name="output", extension=".svg"):
    """通过时间戳生成唯一文件名"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return os.path.join(output_dir, f"{base_name}_{timestamp}{extension}")

def process_all_iq_files(iq_folder, svg_output_path='./temp', max_slices=1000):
    if not os.path.exists(svg_output_path):
        os.makedirs(svg_output_path)
    """处理文件夹中的所有 IQ 文件并将信号拼接"""
    print(f"开始处理 IQ 文件夹: {iq_folder}")
    iq_files = glob.glob(os.path.join(iq_folder, '*.iq'))

    if not iq_files:
        print(f"没有找到 IQ 文件在路径: {iq_folder}")
        return False

    print(f"找到 {len(iq_files)} 个 IQ 文件")
    all_signals = []
    all_results = []

    for iq_file in iq_files:
        print(f"正在处理文件: {iq_file}")
        signal, final_class = doSerialModel_single_file(iq_file, SNET, max_slices)  # 传递 max_slices 参数
        if signal is not None:
            # 拼接所有的结果和信号
            all_signals.append(signal)
            all_results.append(np.full_like(signal, final_class))  # 使用最终分类结果标记整段信号

    # 将所有文件的信号拼接在一起
    if all_signals:
        all_signals_concat = np.concatenate(all_signals)
        all_results_concat = np.concatenate(all_results)

        print("拼接所有的信号并绘制图像...")
        # 绘制拼接后的图像
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 6))

        # 绘制所有信号的拼接结果
        time_plot(all_signals_concat, 3125000, '串行原始信号', ax1, True, title_position='top')

        # 映射并绘制标记结果
        time_plot(all_results_concat, 3125000, '标记结果', ax2, False, title_position='bottom', is_mapped=True)

        # 保存拼接后的图像为 SVG
        combined_svg_filename = generate_unique_filename(svg_output_path, "combined_result")
        img_buf = BytesIO()
        plt.savefig(img_buf, format='svg')
        img_buf.seek(0)

        with open(combined_svg_filename, 'wb') as f:
            f.write(img_buf.read())
        print(f"拼接后的 SVG 已保存到 {combined_svg_filename} 文件中。")

        plt.show()

    print("处理完成！")
    return True


# 示例调用
iq_folder = r"G:\831iq\test" # 输入 IQ 文件夹路径
svg_output_path = r"G:\831iq\test0"# SVG 输出文件夹路径
#
# iq_folder = r"F:\831iq\test"
# svg_output_path = r"F:\831iq\test" # SVG 输出文件夹路径







# 主函数部分
if __name__ == "__main__":
    # 初始化你的模型
    # SNET = Model()
    # SNET = BM()
    SNET = SM()
    SNET.load_state_dict(torch.load(r'D:\PyCode\classification\model\model\com_model.pt', map_location="cpu"))
    # SNET.load_state_dict(torch.load(r"D:\PyCode\classification\model\model\bfx_model_195pv.pt", map_location="cpu"))

    SNET.eval()

    # # 设置命令行参数
    # parser = argparse.ArgumentParser(description="请输入待测文件路径.")
    # parser.add_argument('file_path', type=str, help='IQ 数据文件所在的文件夹路径')
    # args = parser.parse_args()


    # 调用函数处理IQ文件
    process_all_iq_files(iq_folder, svg_output_path)