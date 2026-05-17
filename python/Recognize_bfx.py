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
plt.rcParams['font.sans-serif'] = ['SimHei']  # 显示中文
plt.rcParams['axes.unicode_minus'] = False  # 正常显示负号
from matplotlib.patches import Patch

# --- 模型定义与辅助函数 (保持不变) ---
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

# class BM(nn.Module):
#     def __init__(self):
#         super(BM, self).__init__()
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
#         self.fc2 = nn.Linear(128, 2)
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

def normalized(origin_signal):
    y = origin_signal - np.mean(origin_signal)
    max_abs = np.max(np.abs(y))
    return y / max_abs if max_abs != 0 else y

def time2fft(data_I, data_Q):
    data_complex = data_I + 1j * data_Q
    data_fft = np.fft.fftshift(np.fft.fft(data_complex))
    mag = 20 * np.log10(np.abs(data_fft) / (np.max(np.abs(data_fft)) + 1e-12) + 1e-12) - 60
    return np.round(mag, 2)

def time_plot(data, labels, fs, fig_name, ax, show_time=True, title_position='top', iq_file_name=None):
    data_len = len(data)
    data_time = data_len / fs * 1000
    x_list = np.linspace(0, data_time, data_len)
    mapping = {0: ("#edb120", "数据传输"), 1: ("#77ac30", "语音传输"), -1: ("#dddddd", "其他类")}
    ax.plot(x_list, data, color="blue", label="原始信号", linewidth=1.0)
    unique_labels = np.unique(labels)
    for label in unique_labels:
        if label in mapping:
            color, _ = mapping[label]
            indices = np.where(labels == label)[0]
            if len(indices) > 0:
                start_indices = np.split(indices, np.where(np.diff(indices) > 1)[0] + 1)
                for segment in start_indices:
                    ax.axvspan(x_list[segment[0]], x_list[segment[-1]], color=color, alpha=0.9)
    if iq_file_name:
        num_files = len(iq_file_name)
        file_duration = data_time / num_files
        for idx, file_name in enumerate(iq_file_name):
            file_start_time = idx * file_duration
            file_end_time = (idx + 1) * file_duration
            text_y_pos = np.max(data) + 0.05 * (np.max(data) - np.min(data))
            ax.text((file_start_time + file_end_time) / 2, text_y_pos, f"文件 {idx + 1}", fontsize=12, ha='center', va='bottom', color='black', bbox=dict(facecolor='white', alpha=0.5, edgecolor='none'))
    legend_elements = [Patch(facecolor=mapping[label][0], edgecolor='k', label=mapping[label][1]) for label in unique_labels if label in mapping]
    ax.grid(True)
    if title_position == 'top': ax.set_title(fig_name, fontsize=20, pad=5, color="darkred")
    else: ax.set_title(fig_name, fontsize=20, pad=10, loc='center', y=-0.2, color="darkred")
    if show_time: ax.set_xlabel('时间(ms)', fontsize=12)
    else: ax.set_xticklabels([])
    data_min, data_max = np.min(data), np.max(data)
    edge = (data_max - data_min) * 0.2
    ax.set_ylim([data_min - edge, data_max + edge])
    ax.set_xlim([0, data_time])
    ax.tick_params(axis='both', which='major', labelsize=13)
    ax.legend(handles=legend_elements, loc='lower right', fontsize=12)
    if isinstance(iq_file_name, list):
        num_files = len(iq_file_name)
        file_duration = data_time / num_files
        for idx, name in enumerate(iq_file_name):
            file_start_time = idx * file_duration
            file_end_time = (idx + 1) * file_duration
            segment_indices = np.where((x_list >= file_start_time) & (x_list < file_end_time))[0]
            result_text = "无结果"
            if len(segment_indices) > 0:
                segment_labels = labels[segment_indices]
                unique_segment_labels = np.unique(segment_labels)
                result_rates = [str(mapping[label][1]) for label in unique_segment_labels if label in mapping]
                result_text = ", ".join(result_rates)
            ax.text(0.5, -0.25 - 0.05 * idx, f"文件 {idx + 1}: {name}, 数据语音识别结果: {result_text}", fontsize=16, ha='center', va='center', transform=ax.transAxes, color='darkblue')
    ax.grid(True)
    ax.tick_params(axis='both', which='major', labelsize=13)
    plt.subplots_adjust(left=0.05, right=0.95, top=0.95, bottom=0.4)

def _predict_single_bfx_file(path, model, max_slices=1000):
    """(内部函数) 处理单个被复线文件，返回信号和最终分类结果"""
    try:
        sample_length = 100000
        classifications = []
        MAX_POINTS_TO_READ = 5_000_000
        data = np.fromfile(path, dtype='float32', count=MAX_POINTS_TO_READ)
        data_I = normalized(data[::2])
        data_Q = normalized(data[1::2])
        num_segments = len(data_I) // sample_length
        if num_segments == 0: return data_I, -1
        selected_segments = random.sample(range(num_segments), min(max_slices, num_segments))
        for i in selected_segments:
            fft_data = time2fft(data_I[i * sample_length: (i + 1) * sample_length],
                                data_Q[i * sample_length: (i + 1) * sample_length]).reshape(1, 1, -1)
            with torch.no_grad():
                prediction = model(torch.from_numpy(fft_data).to(dtype=torch.float32))
                probabilities = F.softmax(prediction, dim=1)
                predicted_class = probabilities.argmax(dim=1).item()
                classifications.append(predicted_class if probabilities.max() >= 0.9 else -1)
        final_class = Counter(classifications).most_common(1)[0][0] if classifications else -1
        return data_I, final_class
    except Exception as e:
        print(f"Error processing bfx file {path}: {e}")
        return None, None

def generate_bfx_svg(iq_file_paths, model, output_dir, max_slices=10):
    """【核心函数】处理一批被复线文件，并将结果绘制在同一个SVG中"""
    all_signals, all_results, all_file_names = [], [], []
    for iq_file in iq_file_paths:
        if not os.path.exists(iq_file): continue
        signal, final_class = _predict_single_bfx_file(iq_file, model, max_slices)
        if signal is not None:
            all_signals.append(signal)
            all_results.append(np.full_like(signal, final_class))
            all_file_names.append(os.path.basename(iq_file))
    if not all_signals: return None
    all_signals_concat = np.concatenate(all_signals)
    all_results_concat = np.concatenate(all_results)
    fig, ax = plt.subplots(1, 1, figsize=(12, 8))
    time_plot(all_signals_concat, all_results_concat, 50000000, '被复线信号分析 (批量)', ax, True, 'top', iq_file_name=all_file_names)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    svg_filename = f"bfx_batch_result_{timestamp}.svg"
    svg_filepath = os.path.join(output_dir, svg_filename)
    plt.savefig(svg_filepath, format='svg')
    plt.close(fig)
    return svg_filepath
