# -*- coding: utf-8 -*-
import os
import numpy as np
import torch
import torch.nn as nn

# --- 1. 全局设置 ---
# 检查是否有可用的GPU (CUDA)，否则使用CPU
# 确保此设置与您的训练脚本一致
device = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")


# --- 2. 模型定义 ---
# 必须与您用于训练的模型结构完全相同
# 从您的 show_shape.py 脚本中复制

class Bottlrneck(nn.Module):
    def __init__(self, In_channel, Med_channel, Out_channel, downsample=False):
        super(Bottlrneck, self).__init__()
        self.stride = 2 if downsample else 1
        self.layer = nn.Sequential(
            nn.Conv1d(In_channel, Med_channel, 3, self.stride, 1), nn.BatchNorm1d(Med_channel), nn.ReLU(),
            nn.Conv1d(Med_channel, Out_channel, 3, 1, 1), nn.BatchNorm1d(Out_channel), nn.ReLU(),
        )
        self.res_layer = nn.Conv1d(In_channel, Out_channel, 1,
                                   self.stride) if In_channel != Out_channel or downsample else None

    def forward(self, x):
        return self.layer(x) + (self.res_layer(x) if self.res_layer is not None else x)


class IBNBottleneck1D(nn.Module):
    def __init__(self, in_channels, out_channels, stride=1, downsample=None, IN=True):
        super(IBNBottleneck1D, self).__init__()
        self.conv1 = nn.Conv1d(in_channels, out_channels, kernel_size=1, bias=False)
        self.bn1 = nn.BatchNorm1d(out_channels)
        self.conv2 = nn.Conv1d(out_channels, out_channels, kernel_size=3, stride=stride, padding=1, bias=False)
        self.bn2 = nn.BatchNorm1d(out_channels)
        self.conv3 = nn.Conv1d(out_channels, out_channels, kernel_size=1, bias=False)
        self.bn3 = nn.BatchNorm1d(out_channels)
        self.IN = nn.InstanceNorm1d(out_channels, affine=True) if IN else None
        self.relu = nn.ReLU(inplace=True)
        self.downsample = downsample

    def forward(self, x):
        residual = self.downsample(x) if self.downsample is not None else x
        out = self.relu(self.bn1(self.conv1(x)))
        out = self.relu(self.bn2(self.conv2(out)))
        out = self.bn3(self.conv3(out))
        out += residual
        if self.IN is not None: out = self.IN(out)
        return self.relu(out)


class Model(nn.Module):
    def __init__(self, in_channels=1, num_class=4, dropout_rate=0.5):
        super(Model, self).__init__()
        self.c = 8
        self.features = nn.Sequential(
            nn.Conv1d(in_channels, self.c, kernel_size=7, stride=2, padding=3), IBNBottleneck1D(self.c, self.c),
            nn.MaxPool1d(3, 2, 1), nn.Dropout1d(0.1),
            Bottlrneck(self.c, self.c, self.c, False), IBNBottleneck1D(self.c, self.c),
            Bottlrneck(self.c, self.c, self.c, False), nn.Dropout1d(0.1),
            Bottlrneck(self.c, self.c * 2, self.c * 2, True), IBNBottleneck1D(self.c * 2, self.c * 2),
            Bottlrneck(self.c * 2, self.c * 2, self.c * 2, False), nn.Dropout1d(0.2),
            Bottlrneck(self.c * 2, self.c * 4, self.c * 4, True), Bottlrneck(self.c * 4, self.c * 4, self.c * 4, False),
            nn.Dropout1d(0.2),
            Bottlrneck(self.c * 4, self.c * 8, self.c * 8, True), Bottlrneck(self.c * 8, self.c * 8, self.c * 8, False),
            nn.AdaptiveAvgPool1d(1)
        )
        self.classifier = nn.Sequential(
            nn.Dropout(dropout_rate), nn.Linear(self.c * 8, self.c * 4), nn.ReLU(),
            nn.Dropout(dropout_rate * 0.5), nn.Linear(self.c * 4, num_class)
        )

    def forward(self, x):
        x = self.features(x)
        x = x.view(-1, self.c * 8)
        return self.classifier(x)


# --- 3. 单文件预测函数 ---
def predict_single_file(model_path, file_path, max_length=10000):
    """
    加载一个训练好的模型，并对单个.npy文件进行分类预测。

    参数:
    model_path (str): 已训练模型的.pt文件路径。
    file_path (str): 需要预测的单个.npy文件的路径。
    max_length (int): 数据的最大长度，需要与训练时CustomDataset中的设置保持一致。
    """
    # 检查模型和文件是否存在
    if not os.path.exists(model_path):
        print(f"错误：在路径 {model_path} 未找到模型文件。")
        return
    if not os.path.exists(file_path):
        print(f"错误：在路径 {file_path} 未找到NPY文件。")
        return

    # 加载模型
    try:
        model = Model(num_class=4).to(device)
        model.load_state_dict(torch.load(model_path, map_location=device))
        model.eval()  # 设置为评估模式，这对于BN层和Dropout层很重要
        print(f"INFO: 模型已从 {model_path} 加载。")
    except Exception as e:
        print(f"错误：加载模型失败。原因: {e}")
        return

    # 加载并预处理.npy文件
    try:
        data = np.load(file_path).astype(np.float32)
        print(f"INFO: NPY文件已从 {file_path} 加载，原始维度: {data.shape}")

        # 展平数据，与CustomDataset中的逻辑保持一致
        if data.ndim > 1:
            data = data.flatten()

        # 填充或截断数据以匹配模型输入长度
        current_length = len(data)
        if current_length > max_length:
            data = data[:max_length]
            print(f"INFO: 数据长度 ({current_length}) 大于最大长度 ({max_length})，已截断。")
        elif current_length < max_length:
            padding = np.zeros(max_length - current_length, dtype=np.float32)
            data = np.concatenate([data, padding])
            print(f"INFO: 数据长度 ({current_length}) 小于最大长度 ({max_length})，已填充。")

        # 转换为Tensor并增加必要的维度 (batch, channel)
        # 最终维度应为 [1, 1, max_length]
        data_tensor = torch.from_numpy(data).float().unsqueeze(0).unsqueeze(0)
        data_tensor = data_tensor.to(device)

        # 执行预测
        with torch.no_grad():  # 在评估时关闭梯度计算，可以节省计算资源
            output = model(data_tensor)
            # 获取softmax概率
            probabilities = torch.softmax(output, dim=1).squeeze().cpu().numpy()
            # 获取概率最高的类别作为预测结果
            prediction = probabilities.argmax()

        print("\n--- 预测结果 ---")
        print(f"👉 预测类别: {prediction}")
        print("\n各个类别的置信度:")
        for i, prob in enumerate(probabilities):
            print(f"  - 类别 {i}: {prob:.4f} ({prob:.2%})")

    except Exception as e:
        print(f"错误：处理NPY文件时发生意外。原因: {e}")


# --- 4. 程序主入口 ---
if __name__ == '__main__':
    # ---【重要】请根据您的实际情况修改以下两个路径 ---

    # 1. 设置您训练好的模型的路径
    #    这应该是您通过 `show_shape.py` 训练并保存的 .pt 文件
    MODEL_PATH = '../model/my_final_model_v4.pt'

    # 2. 设置您想要测试的单个 .npy 文件的路径
    #    请将下面的示例路径替换为您的真实文件路径
    NPY_FILE_PATH = r"C:\Users\luda403\Desktop\8-14\测试\3\iq_data_831-59-60_1756632580178_WithNoise_20250831_172951_slice_0595_test.npy"  # <--- 修改这里

    print(f"INFO: 使用 {device} 设备进行预测。")
    print("-" * 50)

    # 检查路径是否被修改
    if 'your_file.npy' in NPY_FILE_PATH:
        print("警告: 您还没有修改 `NPY_FILE_PATH` 变量，请在代码中设置您要测试的.npy文件路径。")
    else:
        # 调用预测函数
        predict_single_file(model_path=MODEL_PATH, file_path=NPY_FILE_PATH)
