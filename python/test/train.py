# -*- coding: utf-8 -*-
import os
import glob
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.metrics import confusion_matrix, accuracy_score
import seaborn as sns
import matplotlib.pyplot as plt
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset

# 从我们统一的模块中导入核心IQ处理函数
# 确保 iq_processor.py 文件与此脚本在同一目录下
from iq_processor import process_iq_segment
from ModelCNN1 import ModelCNN1

from bottle import Model

# --- PyTorch 1D-CNN 模型定义 ---





def process_chunk(chunk, cut_len):
    num_segments = len(chunk) // (cut_len * 2)
    processed_segments = [process_iq_segment(chunk[i * cut_len * 2:(i + 1) * cut_len * 2], cut_len) for i in
                          range(num_segments)]
    valid_segments = [s for s in processed_segments if s is not None]
    return np.concatenate(valid_segments, axis=0) if valid_segments else None


def load_and_process_iq_files(file_paths, label, cut_len, data_type_str):
    """从IQ文件路径列表加载并处理数据"""
    all_data = []
    dtype = np.dtype(data_type_str)
    chunk_size_bytes = 500 * 1024 * 1024
    chunk_size_items = (chunk_size_bytes // dtype.itemsize) // 2 * 2

    for file_path in file_paths:
        try:
            with open(file_path, 'rb') as f:
                while True:
                    chunk = np.fromfile(f, dtype=dtype, count=chunk_size_items)
                    if len(chunk) == 0: break
                    processed = process_chunk(chunk, cut_len)
                    if processed is not None: all_data.append(processed)
        except Exception as e:
            print(f"读取文件 {os.path.basename(file_path)} 时出错: {e}")

    if not all_data: return None, None

    X = np.concatenate(all_data, axis=0)
    y = np.full(X.shape[0], label, dtype=np.int64)
    return X, y


def plot_confusion_matrix(y_true, y_pred, class_names):
    cm = confusion_matrix(y_true, y_pred)
    plt.figure(figsize=(10, 8))
    sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', xticklabels=class_names, yticklabels=class_names)
    plt.xlabel('Predicted Label')
    plt.ylabel('True Label')
    plt.title('Confusion Matrix')
    plt.savefig('confusion_matrix_pytorch.png')
    plt.show()


if __name__ == '__main__':
    # --- 1. 配置参数 ---
    BASE_DATA_PATH = r"C:\Users\luda403\Desktop\1018辐射"  # <--- 修改: 包含所有类别IQ文件夹的根目录
    SAMPLE_LENGTH = 100000
    TEST_SPLIT_SIZE = 0.2  # 20%的数据用于测试

    # 定义类别、标签和每个类别的数据类型
    CLASS_CONFIG = {
        'com': {'label': 0, 'dtype': 'float32'},
        'net': {'label': 1, 'dtype': 'float32'},
        'bfx': {'label': 2, 'dtype': 'float32'},
        'vga': {'label': 3, 'dtype': 'float32'}
    }

    # --- 2. 加载、处理并划分数据 ---
    print("开始从IQ文件加载和处理数据...")

    # --- 核心修正：创建独立的训练集和测试集列表以防止数据泄露 ---
    X_train_all, y_train_all = [], []
    X_test_all, y_test_all = [], []
    class_names = list(CLASS_CONFIG.keys())

    for class_name, config in CLASS_CONFIG.items():
        folder_path = os.path.join(BASE_DATA_PATH, class_name)
        iq_files = glob.glob(os.path.join(folder_path, '**', '*.iq'), recursive=True)

        if not iq_files:
            print(f"警告: 在 '{folder_path}' 及其所有子文件夹中未找到任何 .iq 文件。")
            continue

        # --- 第一次划分：严格按文件划分训练集和测试集，确保来自同一文件的数据不会同时出现在训练和测试集中 ---
        train_files, test_files = train_test_split(iq_files, test_size=TEST_SPLIT_SIZE, random_state=42)

        # --- 处理训练文件并添加到独立的训练列表 ---
        print(f"处理类别 '{class_name}' (训练集)...")
        X_train_class, y_train_class = load_and_process_iq_files(train_files, config['label'], SAMPLE_LENGTH,
                                                                 config['dtype'])
        if X_train_class is not None:
            X_train_all.append(X_train_class)
            y_train_all.append(y_train_class)

        # --- 处理测试文件并添加到独立的测试列表 ---
        print(f"处理类别 '{class_name}' (测试集)...")
        X_test_class, y_test_class = load_and_process_iq_files(test_files, config['label'], SAMPLE_LENGTH,
                                                               config['dtype'])
        if X_test_class is not None:
            X_test_all.append(X_test_class)
            y_test_all.append(y_test_class)

    # --- 新增安全检查: 确保训练集或测试集不为空 ---
    if not X_train_all or not X_test_all:
        print("\n错误：未能从指定路径加载足够的训练数据或测试数据。")
        print(f"请检查BASE_DATA_PATH ('{BASE_DATA_PATH}') 是否正确，以及其子文件夹中是否确实包含 .iq 文件。")
        exit()

    # --- 核心修正：分别拼接训练和测试数据，不再进行第二次错误划分 ---
    X_train = np.concatenate(X_train_all, axis=0)
    y_train = np.concatenate(y_train_all, axis=0)
    X_test = np.concatenate(X_test_all, axis=0)
    y_test = np.concatenate(y_test_all, axis=0)

    # --- 3. 准备PyTorch数据加载器 ---
    if X_train.ndim == 3: X_train = X_train.reshape(X_train.shape[0], X_train.shape[2])
    if X_test.ndim == 3: X_test = X_test.reshape(X_test.shape[0], X_test.shape[2])

    X_train_tensor = torch.from_numpy(X_train).unsqueeze(1).float()
    y_train_tensor = torch.from_numpy(y_train).long()
    X_test_tensor = torch.from_numpy(X_test).unsqueeze(1).float()
    y_test_tensor = torch.from_numpy(y_test).long()

    train_dataset = TensorDataset(X_train_tensor, y_train_tensor)
    test_dataset = TensorDataset(X_test_tensor, y_test_tensor)
    train_loader = DataLoader(dataset=train_dataset, batch_size=16, shuffle=True)
    test_loader = DataLoader(dataset=test_dataset, batch_size=16, shuffle=False)

    # --- 4. 训练模型 ---
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print(f"将使用设备: {device}")
    model =  Model().to(device)  # 动态设置类别数
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.Adam(model.parameters(), lr=0.003)

    print("开始训练PyTorch模型...")
    for epoch in range(10):  # 训练10个周期
        model.train()
        for i, (data, labels) in enumerate(train_loader):
            data, labels = data.to(device), labels.to(device)
            outputs = model(data)
            loss = criterion(outputs, labels)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            if (i + 1) % 100 == 0:
                print(f'Epoch [{epoch + 1}/10], Step [{i + 1}/{len(train_loader)}], Loss: {loss.item():.4f}')

    # --- 5. 评估模型 ---
    print("\n开始评估模型...")
    model.eval()
    all_preds, all_labels = [], []
    with torch.no_grad():
        for data, labels in test_loader:
            data, labels = data.to(device), labels.to(device)
            outputs = model(data)
            _, predicted = torch.max(outputs.data, 1)
            all_preds.extend(predicted.cpu().numpy())
            all_labels.extend(labels.cpu().numpy())

    accuracy = accuracy_score(all_labels, all_preds)
    print(f'测试集准确率: {100 * accuracy:.2f} %')
    plot_confusion_matrix(all_labels, all_preds, class_names)

    # --- 6. 保存模型 ---
    MODEL_SAVE_PATH = '1018fushe_bottle..pth'
    torch.save(model.state_dict(), MODEL_SAVE_PATH)
    print(f"模型已保存至: {MODEL_SAVE_PATH}")