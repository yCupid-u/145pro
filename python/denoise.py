import glob
import os
import numpy as np
import pandas as pd
import torch
from matplotlib import pyplot as plt
from io import BytesIO
from sklearn.metrics import mean_squared_error



plt.rcParams['font.sans-serif'] = ['SimHei']  # 显示中文
plt.rcParams['axes.unicode_minus'] = False  # 正常显示负号

NOISE_PUBLIC_PATH = "/noise"
SERIAL_MODEL_PATH = r"C:\Users\luda403\Desktop\8-13新模型\com_model_epoch70_813.pth"
NET_MODEL_PATH = "/home/jmucec/yeqipeng/各种项目/去噪/model/NetModel/model_epoch49.pth"
BFX_MODEL_PATH = "/home/jmucec/yeqipeng/各种项目/去噪/model/BfxModel/model_epoch47.pth"
VGA_MODEL_PATH = "/home/jmucec/yeqipeng/各种项目/去噪/model/VGAModel/model_epoch25.pth"
SVG_OUTPUT_PATH=r"C:\Users\luda403\Desktop\output.svg"
#
# NOISE_PUBLIC_PATH = "/noise"
# SERIAL_MODEL_PATH = "/home/jmucec/yeqipeng/各种项目/去噪/model/SerialModel/model_epoch34.pth"
# NET_MODEL_PATH = "/home/jmucec/yeqipeng/各种项目/去噪/model/NetModel/model_epoch49.pth"
# BFX_MODEL_PATH = "/home/jmucec/yeqipeng/各种项目/去噪/model/BfxModel/model_epoch47.pth"
# VGA_MODEL_PATH = "/home/jmucec/yeqipeng/各种项目/去噪/model/VGAModel/model_epoch25.pth"
# SVG_OUTPUT_PATH="/home/jmucec/yeqipeng/各种项目/去噪/output.svg"
def concatenate(denoised_data):
    denoised_data = np.concatenate(denoised_data, axis=0)
    return denoised_data.reshape(1, -1)


def normalize(data):
    y = data - np.mean(data)
    y = y / np.max(np.abs(y))
    return y


def split(data, sample_length=10000):
    data = data.T
    result_data = []
    splitted_files_num = len(data) // sample_length
    for i in range(splitted_files_num):
        sample = data[0 + i * sample_length:(i + 1) * sample_length]
        result_data.append(sample)
    data = np.array(result_data)
    return np.array(data)


def denoiseserial(split_data):
    model = torch.load(SERIAL_MODEL_PATH, map_location="cpu")
    denoised_data = []
    for segment in split_data:
        segment = segment.reshape(1, 1, -1)
        segment = torch.from_numpy(segment).to(torch.float32)
        with torch.no_grad():
            denoised_segment = model(segment)
        denoised_data.append(denoised_segment.cpu().numpy())
    return np.array(denoised_data)


def denoiseNet(split_data):
    model = torch.load(NET_MODEL_PATH, map_location="cpu")
    denoised_data = []
    for segment in split_data:
        segment = segment.reshape(1, 1, -1)
        segment = torch.from_numpy(segment).to(torch.float32)
        with torch.no_grad():
            denoised_segment = model(segment)
        denoised_data.append(denoised_segment.cpu().numpy())
    return np.array(denoised_data)


def denoiseBfx(split_data):
    model = torch.load(BFX_MODEL_PATH, map_location="cpu")
    denoised_data = []
    for segment in split_data:
        segment = segment.reshape(1, 1, -1)
        segment = torch.from_numpy(segment).to(torch.float32)
        with torch.no_grad():
            denoised_segment = model(segment)
        denoised_data.append(denoised_segment.cpu().numpy())
    return np.array(denoised_data)


def denoiseVGA(split_data):
    model = torch.load(VGA_MODEL_PATH, map_location="cpu")
    denoised_data = []
    for segment in split_data:
        segment = segment.reshape(1, 1, -1)
        segment = torch.from_numpy(segment).to(torch.float32)
        with torch.no_grad():
            denoised_segment = model(segment)
        denoised_data.append(denoised_segment.cpu().numpy())
    return np.array(denoised_data)


def si_sdr(reference, estimation):
    """计算 Scale-Invariant Signal-to-Distortion Ratio (SI-SDR)"""
    reference_energy = np.dot(reference, reference)
    scaling_factor = np.dot(estimation, reference) / reference_energy
    target_signal = scaling_factor * reference
    noise_signal = estimation - target_signal
    sdr = 10 * np.log10(np.dot(target_signal, target_signal) / np.dot(noise_signal, noise_signal))
    return sdr

def calculate_metrics(noisy, clean, denoised):

    """计算 SNR, MSE, PSNR, SI-SDR"""
    snr_before = 10 * np.log10(np.sum(clean ** 2) / np.sum((noisy - clean) ** 2))
    mse_before = mean_squared_error(clean, noisy)
    psnr_before = 20 * np.log10(np.max(clean) / np.sqrt(mse_before))
    si_sdr_before = si_sdr(clean, noisy)

    snr_after = 10 * np.log10(np.sum(clean ** 2) / np.sum((denoised - clean) ** 2))
    mse_after = mean_squared_error(clean, denoised)
    psnr_after = 20 * np.log10(np.max(clean) / np.sqrt(mse_after))
    si_sdr_after = si_sdr(clean, denoised)

    return {
        'before': [snr_before, mse_before, psnr_before, si_sdr_before],
        'after': [snr_after, mse_after, psnr_after, si_sdr_after]
    }


# 绘制比较表
def plot_metrics_comparison_table(metrics, ax):
    # 提取数据，保留四位小数
    before = [f'{x:.4f}' for x in metrics['before']]
    after = [f'{x:.4f}' for x in metrics['after']]

    # 行列标签
    col = ['SNR', 'MSE', 'PSNR', 'SI-SDR']
    row = ['before', 'after']


    # 隐藏坐标轴
    ax.xaxis.set_visible(False)
    ax.yaxis.set_visible(False)
    ax.set_frame_on(False)

    # 绘制表格
    metrics_comparison_table = ax.table(
        cellText    = [before, after],
        rowLabels   = row,
        colLabels   = col,
        rowLoc      = 'left',
        colLoc      = 'left',
        cellLoc     = 'left',
        loc         = 'upper center',
    )

    # 调整表格的布局
    metrics_comparison_table.auto_set_font_size(False) #自动设置字体大小
    metrics_comparison_table.set_fontsize(15)

    # 设置表格边框样式为透明（不可见）
    for key, cell in metrics_comparison_table.get_celld().items():
        cell.set_edgecolor('none')  # 设置边框颜色为透明
        cell.set_linewidth(0)  # 设置边框宽度为0

    # 设置标题并显示图像
    plt.title("特征提取前后对比", loc = 'center')


#
# def time_plot(ax, data, title, fs=1.0):
#     """绘制时间域图"""
#     time_axis = np.linspace(0, len(data) / fs, len(data))
#     ax.plot(time_axis, data)
#     ax.set_title(title)
#     ax.set_xlabel('时间 (s)')
#     ax.set_ylabel('幅值')
def time_plot(ax, data, title):
    """绘制以数据点为横轴的时间域图"""
    time_axis = np.arange(len(data))  # 生成从 0 到 len(data)-1 的数组，表示数据点的索引
    ax.plot(time_axis, data)
    ax.set_title(title)
    ax.set_xlabel('点数')  # 将x轴标签改为"数据点"
    ax.set_ylabel('幅值')  # y轴标签仍为"幅值"



def doSerialModel(path):
    # 读取CSV并转换为NPY
    data = pd.read_csv(path, usecols=[0, 1])
    data_col0 = np.array(data.iloc[:, 0])  # 带噪信号
    data_col1 = np.array(data.iloc[:, 1])  # 原始信号


    # 归一化处理
    noisy_data = normalize(data_col0)
    original_data = normalize(data_col1)
    noisy_data = noisy_data[:int(len(noisy_data) * 0.3)]  # 取前30%的数据
    original_data = original_data[:int(len(original_data) * 0.3)]  # 取前30%的数据

    # 切分处理
    split_data = split(noisy_data)

    # 去噪处理
    denoised_data = denoiseserial(split_data)

    # 拼接小片段
    concatenated_data = concatenate(denoised_data).flatten()
    if (noisy_data.shape[0] != concatenated_data.shape[0]):
        noisy_data = noisy_data[:concatenated_data.shape[0]]
        original_data = original_data[:concatenated_data.shape[0]]
    # 计算去噪前后的SNR, MSE, PSNR, SI-SDR
    metrics = calculate_metrics(noisy_data, original_data, concatenated_data)


    # 创建图像，调整间距
    fig, (ax1, ax2, ax3, ax4) = plt.subplots(4, 1, figsize=(10, 12))
    fig.subplots_adjust(hspace=0.5)  # 增大子图间距

    # 第一张图：带噪信号
    time_plot(ax1, noisy_data, '带噪信号')

    # 第二张图：去噪后的信号
    time_plot(ax2, concatenated_data, '去噪信号')

    # 第三张图：原始信号
    time_plot(ax3, original_data, '原始信号')

    # 第四张图：特征提取前后比较
    plot_metrics_comparison_table(metrics, ax4)


    # 保存为SVG
    img_buf = BytesIO()
    plt.savefig(img_buf, format='svg')
    plt.close(fig)
    img_buf.seek(0)

    # 将返回的SVG保存到本地文件
    with open(SVG_OUTPUT_PATH, 'wb') as f:
        f.write(img_buf.read())
    print("SVG 已保存到 output.svg 文件中。")
    return True


def doNetModel(path):
    # 读取CSV并转换为NPY

    data = pd.read_csv(path, usecols=[0, 1])
    data_col0 = np.array(data.iloc[:, 0])  # 带噪信号
    data_col1 = np.array(data.iloc[:, 1])  # 原始信号

    # 归一化处理
    noisy_data = normalize(data_col0)
    original_data = normalize(data_col1)

    noisy_data = noisy_data[:int(len(data) * 0.1)]  # 取前30%的数据
    original_data = original_data[:int(len(data) * 0.1)]  # 取前30%的数据

    noisy_data = noisy_data[:int(len(noisy_data) * 0.2)]  # 取前30%的数据
    original_data = original_data[:int(len(original_data) * 0.2)]  # 取前30%的数据

    # 切分处理
    split_data = split(noisy_data)

    # 去噪处理
    denoised_data = denoiseNet(split_data)


    # 拼接小片段
    concatenated_data = concatenate(denoised_data).flatten()

    if(noisy_data.shape[0]!= concatenated_data.shape[0]):
        noisy_data = noisy_data[:concatenated_data.shape[0]]
        original_data = original_data[:concatenated_data.shape[0]]

    # 计算去噪前后的SNR, MSE, PSNR, SI-SDR
    metrics = calculate_metrics(noisy_data, original_data, concatenated_data)

    # 创建图像，调整间距
    fig, (ax1, ax2, ax3, ax4) = plt.subplots(4, 1, figsize=(10, 12))
    fig.subplots_adjust(hspace=0.5)  # 增大子图间距

    # 第一张图：带噪信号
    time_plot(ax1, noisy_data, '带噪信号')

    # 第二张图：去噪后的信号
    time_plot(ax2, concatenated_data, '去噪信号')

    # 第三张图：原始信号
    time_plot(ax3, original_data, '原始信号')


    # 第四张图：特征提取前后比较
    plot_metrics_comparison_table(metrics, ax4)

    # 保存为SVG
    img_buf = BytesIO()
    plt.savefig(img_buf, format='svg')
    plt.close(fig)
    img_buf.seek(0)

    # 将返回的SVG保存到本地文件
    with open(SVG_OUTPUT_PATH, 'wb') as f:
        f.write(img_buf.read())
    print("SVG 已保存到 output.svg 文件中。")
    return True


def doBfxModel(path):
    # 读取CSV并转换为NPY
    data = pd.read_csv(path, usecols=[0, 1])
    data_col0 = np.array(data.iloc[:, 0])  # 带噪信号
    data_col1 = np.array(data.iloc[:, 1])  # 原始信号

    # 归一化处理
    noisy_data = normalize(data_col0)
    original_data = normalize(data_col1)

    noisy_data = noisy_data[:int(len(data) * 0.1)]  # 取前30%的数据
    original_data = original_data[:int(len(data) * 0.1)]  # 取前30%的数据

    noisy_data = noisy_data[:int(len(noisy_data) * 0.2)]  # 取前30%的数据
    original_data = original_data[:int(len(original_data) * 0.2)]  # 取前30%的数据

    # 切分处理
    split_data = split(noisy_data)

    # 去噪处理
    denoised_data = denoiseBfx(split_data)

    # 拼接小片段
    concatenated_data = concatenate(denoised_data).flatten()
    if(noisy_data.shape[0]!= concatenated_data.shape[0]):
        noisy_data = noisy_data[:concatenated_data.shape[0]]
        original_data = original_data[:concatenated_data.shape[0]]
    # 计算去噪前后的SNR, MSE, PSNR, SI-SDR
    metrics = calculate_metrics(noisy_data, original_data, concatenated_data)

    # 创建图像，调整间距
    fig, (ax1, ax2, ax3, ax4) = plt.subplots(4, 1, figsize=(10, 12))
    fig.subplots_adjust(hspace=0.5)  # 增大子图间距

    # 第一张图：带噪信号
    time_plot(ax1, noisy_data, '带噪信号')

    # 第二张图：去噪后的信号
    time_plot(ax2, concatenated_data, '去噪信号')

    # 第三张图：原始信号
    time_plot(ax3, original_data, '原始信号')

    # 第四张图：特征提取前后比较
    plot_metrics_comparison_table(metrics, ax4)

    # 保存为SVG
    img_buf = BytesIO()
    plt.savefig(img_buf, format='svg')
    plt.close(fig)
    img_buf.seek(0)

    # 将返回的SVG保存到本地文件
    with open(SVG_OUTPUT_PATH, 'wb') as f:
        f.write(img_buf.read())
    print("SVG 已保存到 output.svg 文件中。")
    return True


def doVGAModel(path):
    # 读取CSV并转换为NPY
    data = pd.read_csv(path, usecols=[0, 1])
    data_col0 = np.array(data.iloc[:, 0])  # 带噪信号
    data_col1 = np.array(data.iloc[:, 1])  # 原始信号
    # 归一化处理
    noisy_data = normalize(data_col0)
    original_data = normalize(data_col1)

    # noisy_data = noisy_data[:int(len(data) * 0.1)]  # 取前30%的数据
    # original_data = original_data[:int(len(data) * 0.1)]  # 取前30%的数据
    #
    # noisy_data = noisy_data[:int(len(noisy_data) * 0.2)]  # 取前30%的数据
    # original_data = original_data[:int(len(original_data) * 0.2)]  # 取前30%的数据

    # 切分处理
    split_data = split(noisy_data)

    # 去噪处理
    denoised_data = denoiseVGA(split_data)

    # 拼接小片段
    concatenated_data = concatenate(denoised_data).flatten()
    if (noisy_data.shape[0] != concatenated_data.shape[0]):
        noisy_data = noisy_data[:concatenated_data.shape[0]]
        original_data = original_data[:concatenated_data.shape[0]]
    # 计算去噪前后的SNR, MSE, PSNR, SI-SDR
    metrics = calculate_metrics(noisy_data, original_data, concatenated_data)

    # 创建图像，调整间距
    fig, (ax1, ax2, ax3, ax4) = plt.subplots(4, 1, figsize=(10, 12))
    fig.subplots_adjust(hspace=0.5)  # 增大子图间距

    # 第一张图：带噪信号
    time_plot(ax1, noisy_data, '带噪信号')

    # 第二张图：去噪后的信号
    time_plot(ax2, concatenated_data, '去噪信号')

    # 第三张图：原始信号
    time_plot(ax3, original_data, '原始信号')

    # 第四张图：特征提取前后比较
    plot_metrics_comparison_table(metrics, ax4)

    # 保存为SVG
    img_buf = BytesIO()
    plt.savefig(img_buf, format='svg')
    plt.close(fig)
    img_buf.seek(0)

    # 将返回的SVG保存到本地文件
    with open(SVG_OUTPUT_PATH, 'wb') as f:
        f.write(img_buf.read())
    print("SVG 已保存到 output.svg 文件中。")
    return True

if __name__ == '__main__':
    # 示例路径
    path = r"C:\Users\luda403\Desktop\8-3示波器\示波器\com\com9600.csv"  # 替换为实际的CSV文件路径

    # 调用不同模型的去噪函数
    doSerialModel(path)
    # doNetModel(path)
    # doBfxModel(path)
    # doVGAModel(path)

    print("所有模型处理完成。")