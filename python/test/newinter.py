import os
import numpy as np
import torch
import torch.nn as nn
import time

# --- 关键依赖 ---
# 请确保 iqprocess.py 文件与此脚本位于同一目录，或者在Python的搜索路径中
# 这个模块包含了从 recnew.py 中使用的核心IQ处理函数
try:
    from 中.test.iqprocess import process_iq_segment
except ImportError:
    print("错误：无法导入 'iqprocess' 模块。")
    print("请确保您有一个名为 iqprocess.py 的文件，并且它和本脚本在同一个文件夹下。")
    print("这个文件应该包含一个名为 process_iq_segment 的函数。")
    # 如果没有这个文件，程序将无法运行，在此退出
    exit()

# --- 1. 全局设置 ---
device = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")


# --- 2. 模型定义 ---
# 此处模型结构必须与您训练时使用的 show_shape.py 中的模型完全一致
# 我已从您提供的 predict_single_npy.py 文件中复制了完整的模型结构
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


# --- 3. 核心逻辑：数据处理与预测 ---

def process_iq_data_in_memory(iq_data_array, segment_len):
    """
    在内存中处理IQ数据数组，模拟 recnew.py 的核心逻辑。
    这个函数接收一个 Numpy 数组，返回处理后的特征数组。
    """
    # 计算可以从IQ数据中提取多少个完整的段
    num_segments = len(iq_data_array) // (segment_len * 2)
    if num_segments == 0:
        return None  # 如果数据太短，无法处理

    all_processed_data = []
    for i in range(num_segments):
        start = i * segment_len * 2
        end = (i + 1) * segment_len * 2
        segment_iq = iq_data_array[start:end]

        # 调用从 iqprocess.py 导入的核心处理函数
        processed_data = process_iq_segment(segment_iq, segment_len=segment_len)
        if processed_data is not None:
            all_processed_data.append(processed_data)

    if not all_processed_data:
        return None

    # 将所有处理过的片段数据合并成一个大的Numpy数组
    return np.concatenate(all_processed_data, axis=0)


def predict_from_iq_file(model, iq_file_path, data_type_str, segment_len=100000, max_length=10000):
    """
    【核心API函数】
    加载并处理单个IQ文件，然后使用加载的模型进行预测。

    参数:
    model (torch.nn.Module): 已经加载并设置为评估模式的PyTorch模型。
    iq_file_path (str): 原始IQ数据文件的路径。
    data_type_str (str): IQ文件的数据类型，如 'float32' 或 'int16'。
    segment_len (int): 从 recnew.py 中来的处理片段长度。
    max_length (int): 从 show_shape.py 中来的模型输入最大长度。
    """
    if not os.path.exists(iq_file_path):
        print(f"错误：IQ文件未找到: {iq_file_path}")
        return None

    # 1. 读取并预处理IQ数据 (recnew.py 的逻辑)
    try:
        # 从文件中读取所有IQ数据到内存
        dtype = np.dtype(data_type_str)
        raw_iq_data = np.fromfile(iq_file_path, dtype=dtype)
        print(f"INFO: 已从 {iq_file_path} 读取原始IQ数据，形状: {raw_iq_data.shape}")

        # 在内存中处理IQ数据，生成特征
        processed_features = process_iq_data_in_memory(raw_iq_data, segment_len)

        if processed_features is None:
            print("警告：从IQ文件中未能提取任何有效特征。")
            return []

        print(f"INFO: IQ数据已处理完毕，共提取 {processed_features.shape[0]} 个样本。")

    except Exception as e:
        print(f"错误：处理IQ文件 {iq_file_path} 时失败。原因: {e}")
        return None

    # 2. 逐一样本进行预测 (predict_single_npy.py 的逻辑)
    all_predictions = []
    with torch.no_grad():
        for i, sample_data in enumerate(processed_features):
            # 展平、填充或截断，与训练时完全一致
            if sample_data.ndim > 1:
                sample_data = sample_data.flatten()

            current_length = len(sample_data)
            if current_length > max_length:
                sample_data = sample_data[:max_length]
            elif current_length < max_length:
                padding = np.zeros(max_length - current_length, dtype=np.float32)
                sample_data = np.concatenate([sample_data, padding])

            # 转换为Tensor并调整维度以匹配模型输入 [1, 1, max_length]
            data_tensor = torch.from_numpy(sample_data).float().unsqueeze(0).unsqueeze(0).to(device)

            # 模型推理
            output = model(data_tensor)
            probabilities = torch.softmax(output, dim=1).squeeze().cpu().numpy()
            prediction = probabilities.argmax()

            # 记录每个样本的预测结果
            all_predictions.append({
                "sample_index": i,
                "predicted_class": int(prediction),
                "probabilities": {cls: f"{prob:.4f}" for cls, prob in enumerate(probabilities)}
            })

    return all_predictions


# --- 4. 程序主入口 ---
if __name__ == '__main__':
    start_time = time.time()

    # --- 【重要】请根据您的实际情况修改以下参数 ---

    # 1. 设置您训练好的模型的路径
    MODEL_PATH = '../model/my_final_model_v4.pt'

    # 2. 设置您想要测试的单个 .iq 文件的路径
    IQ_FILE_PATH = r"D:\WorkSpace\145\projectPY\共享\中\iq_data\831-59-60_1756632580178_WithNoise_20250831_172951\slice_0992.iq"
    # 3. 设置该 .iq 文件对应的数据类型 ('float32' 或 'int16')
    #    这必须与您在 recnew.py 中为该类型文件设置的一致
    DATA_TYPE = 'float32'  # <--- 对于COM文件是float32, NET文件是int16

    print(f"INFO: 使用 {device} 设备进行预测。")
    print("-" * 50)

    # 检查路径和模型是否存在
    if not os.path.exists(MODEL_PATH):
        print(f"致命错误：在路径 {MODEL_PATH} 未找到模型文件。程序退出。")
        exit()
    if 'your_iq_file.iq' in IQ_FILE_PATH or not os.path.exists(IQ_FILE_PATH):
        print("警告: 您还没有正确修改 `IQ_FILE_PATH` 变量，或者文件不存在。")
        print("请在代码中设置您要测试的真实 .iq 文件路径。")
        exit()

    # 加载模型 (一次性加载，可供多次预测使用)
    try:
        prediction_model = Model(num_class=4).to(device)
        prediction_model.load_state_dict(torch.load(MODEL_PATH, map_location=device))
        prediction_model.eval()  # 切换到评估模式
        print(f"INFO: 模型已成功从 {MODEL_PATH} 加载。")
    except Exception as e:
        print(f"致命错误：加载模型失败。原因: {e}")
        exit()

    print("-" * 50)

    # 调用核心API函数进行预测
    results = predict_from_iq_file(
        model=prediction_model,
        iq_file_path=IQ_FILE_PATH,
        data_type_str=DATA_TYPE
    )

    # 打印结果
    if results is not None:
        print(f"\n✅ 对文件 '{os.path.basename(IQ_FILE_PATH)}' 的预测完成。")
        if results:
            # 计算并显示最常见的预测类别作为整个文件的预测结果
            predictions_list = [r['predicted_class'] for r in results]
            most_common_prediction = max(set(predictions_list), key=predictions_list.count)
            print(f"\n--- 综合预测结果 ---")
            print(f"👉 文件主要预测类别: {most_common_prediction}")

            print("\n--- 各样本详细预测 ---")
            for result in results:
                print(f"  - 样本 {result['sample_index']}: "
                      f"预测类别 = {result['predicted_class']}, "
                      f"置信度 = {result['probabilities']}")
        else:
            print("文件中没有可供预测的有效数据段。")

    end_time = time.time()
    print(f"\n总耗时: {end_time - start_time:.2f} 秒")