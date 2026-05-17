import os
import random
from collections import Counter
from datetime import datetime
import numpy as np
from matplotlib import pyplot as plt
from torch import nn
import torch.nn.functional as F
import torch
from scipy.fftpack import fft, fftshift

# ---------------------------------------------------------------------------
# 1. 模型定义与辅助函数 (这部分保持不变)
# ---------------------------------------------------------------------------
plt.rcParams['font.sans-serif'] = ['SimHei']
plt.rcParams['axes.unicode_minus'] = False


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


# class SM(nn.Module):
#     def __init__(self):
#         super(SM, self).__init__()
#         self.conv1 = nn.Conv1d(in_channels=1, out_channels=8, kernel_size=3, stride=1)
#         self.pool1 = nn.MaxPool1d(kernel_size=3, stride=2, padding=1)
#         self.se1 = SELayer(8)
#         self.conv2 = nn.Conv1d(in_channels=8, out_channels=16, kernel_size=5, stride=1)
#         self.pool2 = nn.MaxPool1d(kernel_size=3, stride=2, padding=1)
#         self.conv3 = nn.Conv1d(in_channels=16, out_channels=32, kernel_size=7, stride=1)
#         self.pool3 = nn.MaxPool1d(kernel_size=3, stride=2, padding=1)
#         self.conv4 = nn.Conv1d(in_channels=32, out_channels=64, kernel_size=9, stride=1)
#         self.pool4 = nn.MaxPool1d(kernel_size=3, stride=2, padding=1)
#         self.se4 = SELayer(64)
#         self.flatten = nn.Flatten()
#         self.fc1 = nn.Linear(39616, 128)
#         self.dropout = nn.Dropout(0.1)
#         self.fc2 = nn.Linear(128, 5)
#
#     def forward(self, x):
#         b, c, l = x.shape
#         x = x.reshape(b, 1, l)
#         x = F.relu(self.conv1(x))
#         x = self.pool1(x)
#         x = self.se1(x)
#         x = F.relu(self.conv2(x))
#         x = self.pool2(x)
#         x = F.relu(self.conv3(x))
#         x = self.pool3(x)
#         x = F.relu(self.conv4(x))
#         x = self.pool4(x)
#         x = self.se4(x)
#         x = self.flatten(x)
#         x = F.relu(self.fc1(x))
#         x = self.dropout(x)
#         x = self.fc2(x)
#         return x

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

def process_segments(segments, factor, down_length):
    num_samples = len(segments)
    downsampled_segments = np.zeros((factor, down_length))
    for i in range(down_length):
        for j in range(factor):
            if i * factor + j < num_samples:
                downsampled_segments[j, i] = segments[i * factor + j]
    batch_data = np.concatenate(downsampled_segments, axis=0)
    return batch_data


def normalized(origin_signal):
    y = origin_signal - np.mean(origin_signal)
    max_abs = np.max(np.abs(y))
    return y / max_abs if max_abs != 0 else y


def time2fft(data_I, data_Q):
    data_complex = data_I + 1j * data_Q
    data_fft = fftshift(fft(data_complex))
    abs_fft = np.abs(data_fft)
    max_val = np.max(abs_fft) if np.max(abs_fft) > 0 else 1
    mag = 20 * np.log10(abs_fft / max_val) - 60
    return np.round(mag, 2)


def time_plot(data, fs, fig_name, ax, show_time=True, title_position='top', is_mapped=False):
    data_len = len(data)
    data_time = data_len / fs * 1000
    x_list = np.linspace(0, data_time, data_len)
    if is_mapped:
        ax.plot(x_list, data)
        mapping = {0: 9600, 1: 14400, 2: 19200, 3: 38400, 4: 56000, 5: 57600, 6: 115200, -1: "其他类"}
        ax.set_yticks(list(mapping.keys()))
        ax.set_yticklabels([mapping[i] for i in mapping.keys()])
        ax.set_ylabel('波特率', fontsize=12)
    else:
        ax.plot(x_list, data)
    ax.grid(True)
    if title_position == 'top':
        ax.set_title(fig_name, fontsize=14, pad=20)
    elif title_position == 'bottom':
        ax.set_title(fig_name, fontsize=14, pad=20, loc='center', y=-0.2)
    if show_time:
        ax.set_xlabel('时间(ms)', fontsize=12)
    else:
        ax.set_xticklabels([])
    data_min = np.min(data)
    data_max = np.max(data)
    edge = (data_max - data_min) * 0.2
    ax.set_ylim([data_min - edge, data_max + edge])
    ax.set_xlim([0, data_time])
    plt.subplots_adjust(left=0.1, right=0.9, top=0.9, bottom=0.1)


# ---------------------------------------------------------------------------
# 2. 改造核心处理逻辑，增加详细日志
# ---------------------------------------------------------------------------

def _predict_single_file_class(path, model, max_slices=100):
    """
    (内部函数) 处理单个IQ文件，返回其原始信号和最终的分类结果。
    """
    print(f"  [L2-DEBUG] 开始处理单个文件: {path}")
    try:
        sample_length = 80000
        down_length = 10000
        factor = int(sample_length / down_length)
        classifications = []

        # 检查文件是否存在
        if not os.path.exists(path):
            print(f"  [L2-ERROR] 文件不存在: {path}")
            return None, None

        data = np.fromfile(path, dtype='float32')
        print(f"  [L2-DEBUG] 成功读取文件，数据点数: {len(data)}")

        # # 只使用文件前10%的数据
        # data = data[:int(len(data) * 0.1)]
        # print(f"  [L2-DEBUG] 截取前10%数据后，剩余点数: {len(data)}")

        data_I = normalized(data[::2])
        data_Q = normalized(data[1::2])

        num_segments = len(data_I) // sample_length
        if num_segments == 0:
            print(f"  [L2-WARN] 文件数据不足以分割成长度为 {sample_length} 的数据块。")
            return None, None

        selected_segments = random.sample(range(num_segments), min(max_slices, num_segments))

        for i in selected_segments:
            fft_data = time2fft(data_I[i * sample_length: (i + 1) * sample_length],
                                data_Q[i * sample_length: (i + 1) * sample_length])

            processed_data = process_segments(fft_data, factor, down_length)
            num_sub_segments = len(processed_data) // 10000

            for j in range(num_sub_segments):
                segment = processed_data[j * 10000:(j + 1) * 10000]
                with torch.no_grad():
                    segment_tensor = torch.from_numpy(segment).reshape(1, 1, -1).to(dtype=torch.float32)
                    prediction = model(segment_tensor)
                    probabilities = F.softmax(prediction, dim=1)
                    predicted_class = probabilities.argmax(dim=1).item()

                    if probabilities.max() >= 0.9:
                        classifications.append(predicted_class)
                    else:
                        classifications.append(-1)

        final_class = Counter(classifications).most_common(1)[0][0] if classifications else -1
        print(f"  [L2-DEBUG] 文件处理完成，最终分类为: {final_class}")
        return data_I, final_class

    except Exception as e:
        print(f"  [L2-ERROR] 处理文件 {path} 时发生严重错误: {e}")
        return None, None


def generate_serial_svg(iq_file_paths, model, output_dir, max_slices=100):
    """
    【核心改造函数】处理IQ文件列表，生成一个SVG结果图。
    """
    print(f"[L2-INFO] 开始批量处理 {len(iq_file_paths)} 个串行线文件...")
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    all_signals = []
    all_results = []

    for iq_file in iq_file_paths:
        signal, final_class = _predict_single_file_class(iq_file, model, max_slices)
        if signal is not None:
            all_signals.append(signal)
            all_results.append(np.full_like(signal, final_class))

    if not all_signals:
        print("[L2-ERROR] 警告：在提供的文件列表中，没有找到可处理的有效信号。无法生成结果图。")
        return None

    all_signals_concat = np.concatenate(all_signals)
    all_results_concat = np.concatenate(all_results)

    print("[L2-INFO] 正在绘制拼接后的图像...")
    try:
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 7))
        time_plot(all_signals_concat, 50000000, '串行原始信号 (批量拼接)', ax1, True, title_position='top')
        time_plot(all_results_concat, 50000000, '识别结果 (批量拼接)', ax2, False, title_position='bottom',
                  is_mapped=True)
        plt.tight_layout()

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        svg_filename = f"serial_batch_result_{timestamp}.svg"
        svg_filepath = os.path.join(output_dir, svg_filename)

        plt.savefig(svg_filepath, format='svg')
        plt.close(fig)  # 【重要】关闭图像，释放内存，防止在服务器上卡死
        print(f"[L2-INFO] 拼接后的 SVG 已成功保存到: {svg_filepath}")

        return svg_filepath
    except Exception as e:
        print(f"[L2-ERROR] 绘图或保存SVG时发生错误: {e}")
        return None

