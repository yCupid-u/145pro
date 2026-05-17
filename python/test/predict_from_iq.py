# -*- coding: utf-8 -*-
import os
import numpy as np
from collections import Counter

# 导入PyTorch
import torch
import torch.nn as nn


# --- 核心IQ处理函数 ---
# 这部分代码替换了之前的占位符，提供了一个完整的、可用的处理流程。
def process_iq_segment(segment_iq, segment_len):
    """
    处理单段IQ数据。
    该函数将IQ数据转换为频域特征，以供神经网络使用。
    """
    try:
        # 1. 检查输入数据长度是否正确
        # 期望长度是 segment_len * 2，因为I和Q是交错的
        if len(segment_iq) != segment_len * 2:
            return None

        # 2. 将交错的float数据转换为复数数组
        # I a[0], Q a[1], I a[2], Q a[3] -> I a[0]+j*a[1], I a[2]+j*a[3]
        complex_data = segment_iq[0::2] + 1j * segment_iq[1::2]

        # 3. 执行快速傅里叶变换 (FFT)
        fft_result = np.fft.fft(complex_data)

        # 4. 将零频率分量移动到频谱中心，并计算幅度
        fft_magnitude = np.abs(np.fft.fftshift(fft_result))

        # 5. 特征提取/降采样
        # 原始频谱长度为 100000，模型需要 10000 个特征。
        # 我们通过每10个点取一个来降采样，以保留整个频谱的概览。
        feature_vector = fft_magnitude[::10]

        # 6. 归一化 (可选，但推荐)
        # 防止梯度爆炸或消失，使模型训练更稳定
        mean = np.mean(feature_vector)
        std = np.std(feature_vector)
        if std > 0:
            feature_vector = (feature_vector - mean) / std

        # 7. 调整形状以匹配模型输入要求
        # 最终形状: (1, 1, 10000)
        return feature_vector.reshape(1, 1, -1).astype(np.float32)

    except Exception as e:
        print(f"处理数据段时出错: {e}")
        return None


# --- 1. 从 recnew.py 复制的数据处理函数 ---
def process_chunk(chunk, cut_len):
    """
    使用与recnew.py相同的逻辑处理单个数据块。
    """
    num_segments = len(chunk) // (cut_len * 2)
    all_processed_data = []
    for i in range(num_segments):
        start = i * cut_len * 2
        end = (i + 1) * cut_len * 2
        segment_iq = chunk[start:end]

        # 调用核心处理函数
        processed_data = process_iq_segment(segment_iq, segment_len=cut_len)
        if processed_data is not None:
            all_processed_data.append(processed_data)

    if not all_processed_data:
        return None

    return np.concatenate(all_processed_data, axis=0)


# --- 2. PyTorch 1D-CNN 模型定义 (必须与训练脚本中的完全一致) ---
class CNN1D(nn.Module):
    """一维卷积神经网络模型"""

    def __init__(self, num_classes):
        super(CNN1D, self).__init__()
        self.layer1 = nn.Sequential(
            nn.Conv1d(1, 32, kernel_size=5), nn.BatchNorm1d(32), nn.ReLU(), nn.MaxPool1d(kernel_size=2)
        )
        self.layer2 = nn.Sequential(
            nn.Conv1d(32, 64, kernel_size=5), nn.BatchNorm1d(64), nn.ReLU(), nn.MaxPool1d(kernel_size=2)
        )
        self.flatten = nn.Flatten()
        self.fc1 = nn.Linear(64 * 2497, 128)
        self.relu = nn.ReLU()
        self.dropout = nn.Dropout(0.5)
        self.fc2 = nn.Linear(128, num_classes)

    def forward(self, x):
        out = self.layer1(x);
        out = self.layer2(out);
        out = self.flatten(out)
        out = self.fc1(out);
        out = self.relu(out);
        out = self.dropout(out)
        out = self.fc2(out)
        return out


def process_and_classify_iq(iq_file_path, model, device, cut_len, data_type_str):
    """
    对单个IQ文件进行加载、处理和分类的完整流程。
    """
    if not os.path.exists(iq_file_path):
        return f"错误：文件不存在 {iq_file_path}"

    print(f"\n开始处理并分类文件: {iq_file_path}")

    # --- 数据加载和处理 (参考 recnew.py) ---
    dtype = np.dtype(data_type_str)
    # 设置合理的块大小以避免内存问题
    chunk_size_bytes = 500 * 1024 * 1024
    chunk_size_items = (chunk_size_bytes // dtype.itemsize) // 2 * 2

    processed_data_list = []
    with open(iq_file_path, 'rb') as f:
        while True:
            chunk = np.fromfile(f, dtype=dtype, count=chunk_size_items)
            if len(chunk) == 0:
                break

            # 直接在内存中处理数据块
            result = process_chunk(chunk, cut_len)
            if result is not None:
                processed_data_list.append(result)

    if not processed_data_list:
        return "处理文件后未提取到有效数据，无法分类。"

    # --- 格式化数据为Tensor ---
    # 将所有处理过的数据段合并成一个大的Numpy数组
    X_predict_np = np.concatenate(processed_data_list, axis=0)

    # 重塑数组以匹配模型输入: (n, 1, 10000) -> (n, 10000)
    if X_predict_np.ndim == 3:
        X_predict_np = X_predict_np.reshape(X_predict_np.shape[0], X_predict_np.shape[2])

    # 转换为PyTorch Tensor并增加通道维度: (n, 10000) -> (n, 1, 10000)
    X_tensor = torch.from_numpy(X_predict_np).unsqueeze(1).to(device, dtype=torch.float32)
    print(f"数据处理完成，共生成 {X_tensor.shape[0]} 个样本进行预测。")

    # --- 模型预测 ---
    model.eval()  # 切换到评估模式
    with torch.no_grad():  # 关闭梯度计算以加速
        outputs = model(X_tensor)
        _, predictions_tensor = torch.max(outputs, 1)
        predictions = predictions_tensor.cpu().numpy()

    # --- 结果分析 (多数投票) ---
    if len(predictions) == 0:
        return "模型未能对任何样本生成预测。"

    # 找出被预测次数最多的类别
    most_common_pred = Counter(predictions).most_common(1)[0][0]

    # 将类别索引映射回类别名称 (根据您的训练文件夹)
    class_map = {0: 'COM', 1: 'NET', 2: 'BFX', 3: 'VGA'}
    predicted_class_name = class_map.get(most_common_pred, f"未知类别 {most_common_pred}")

    return f"文件 [{os.path.basename(iq_file_path)}] 的最终预测结果是: 【{predicted_class_name}】"


if __name__ == '__main__':
    # --- 1. 设置参数 ---
    MODEL_PATH = 'pytorch_cnn_model_from_iq.pth'  # 训练好的PyTorch模型文件路径
    IQ_FILE_TO_TEST = r"D:\WorkSpace\145\projectPY\共享\中\iq_data\0901pictures_1756724302433_WithNoise_20250901_185833\slice_0006.iq"   # <--- 修改这里为您要测试的IQ文件
    SAMPLE_LENGTH = 100000  # 必须与训练时一致
    DATA_TYPE = 'float32'  # 必须与测试文件的实际数据类型一致
    NUM_CLASSES = 4  # 必须与训练时的类别数一致

    # --- 2. 加载模型 ---
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print(f"将使用设备: {device}")

    try:
        # 实例化模型结构
        loaded_model = CNN1D(NUM_CLASSES).to(device)
        # 加载训练好的权重
        loaded_model.load_state_dict(torch.load(MODEL_PATH, map_location=device))
        print("模型加载成功！")
    except Exception as e:
        print(f"错误: 找不到或无法加载模型文件 '{MODEL_PATH}'。请确保文件存在且模型定义一致。")
        print(f"详细错误: {e}")
        exit()

    # --- 3. 执行处理和分类 ---
    result = process_and_classify_iq(
        iq_file_path=IQ_FILE_TO_TEST,
        model=loaded_model,
        device=device,
        cut_len=SAMPLE_LENGTH,
        data_type_str=DATA_TYPE
    )

    # --- 4. 打印最终结果 ---
    print("\n" + "=" * 20 + " 分类完成 " + "=" * 20)
    print(result)
    print("=" * 60)

