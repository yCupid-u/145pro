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

# 移除未使用或不匹配的导入，改为导入 AEM 模型类
from model import AEM_4Feat_NormAmp

# --- AEM 训练所需的数据处理：从交错IQ构造三路输入 ---

def _normalize_zscore(x: np.ndarray):
    x = x.astype(np.float32)
    m = x.mean()
    s = x.std()
    if s > 1e-8:
        return (x - m) / s
    return x - m


def process_iq_segment_for_aem(segment_iq: np.ndarray, segment_len: int):
    """
    将一段交错存储的 IQ 浮点数据切成三路：
    - x_iq: (1, 2, L)  供复数FFT分支使用（模型内部会 view_as_complex）
    - x_i : (1, 1, L)  I 通道（归一化）
    - x_q : (1, 1, L)  Q 通道（归一化）
    归一化策略：对每个片段的 I、Q 分别做 z-score；保证训练/推理一致。
    """
    L = segment_len
    if segment_iq.size != 2 * L:
        return None
    # 拆出 I/Q
    I = segment_iq[0::2]
    Q = segment_iq[1::2]
    # 逐通道归一化
    I_n = _normalize_zscore(I)
    Q_n = _normalize_zscore(Q)
    # 组织成模型需要的形状
    x_iq = np.stack([I_n, Q_n], axis=0)[None, ...].astype(np.float32)  # (1,2,L)
    x_i = I_n[None, None, :].astype(np.float32)                         # (1,1,L)
    x_q = Q_n[None, None, :].astype(np.float32)                         # (1,1,L)
    return x_iq, x_i, x_q


def process_chunk_for_aem(chunk: np.ndarray, cut_len: int):
    """把一大块交错IQ按 cut_len 切分，返回三路列表拼接后的 ndarray"""
    num_segments = chunk.size // (cut_len * 2)
    if num_segments == 0:
        return None, None, None
    iq_list, i_list, q_list = [], [], []
    for i in range(num_segments):
        seg = chunk[i * cut_len * 2:(i + 1) * cut_len * 2]
        out = process_iq_segment_for_aem(seg, cut_len)
        if out is None:
            continue
        x_iq, x_i, x_q = out
        iq_list.append(x_iq)
        i_list.append(x_i)
        q_list.append(x_q)
    if not iq_list:
        return None, None, None
    return (
        np.concatenate(iq_list, axis=0),  # [N,2,L]
        np.concatenate(i_list, axis=0),   # [N,1,L]
        np.concatenate(q_list, axis=0),   # [N,1,L]
    )


def load_and_process_iq_files_for_aem(file_paths, label, cut_len, data_type_str):
    """从IQ文件路径列表加载并处理数据，返回 (X_iq, X_i, X_q, y)"""
    dtype = np.dtype(data_type_str)
    chunk_size_bytes = 500 * 1024 * 1024
    chunk_size_items = ((chunk_size_bytes // dtype.itemsize) // 2) * 2

    all_iq, all_i, all_q = [], [], []
    total = 0
    for file_path in file_paths:
        try:
            with open(file_path, 'rb') as f:
                while True:
                    chunk = np.fromfile(f, dtype=dtype, count=chunk_size_items)
                    if chunk.size == 0:
                        break
                    X_iq, X_i, X_q = process_chunk_for_aem(chunk, cut_len)
                    if X_iq is None:
                        continue
                    all_iq.append(X_iq)
                    all_i.append(X_i)
                    all_q.append(X_q)
                    total += X_iq.shape[0]
        except Exception as e:
            print(f"读取文件 {os.path.basename(file_path)} 时出错: {e}")
    if not all_iq:
        return None, None, None, None
    X_iq_all = np.concatenate(all_iq, axis=0)
    X_i_all = np.concatenate(all_i, axis=0)
    X_q_all = np.concatenate(all_q, axis=0)
    y_all = np.full(X_iq_all.shape[0], label, dtype=np.int64)
    return X_iq_all, X_i_all, X_q_all, y_all


def plot_confusion_matrix(y_true, y_pred, class_names):
    # 强制使用固定标签顺序，确保矩阵为 (C x C)
    labels = list(range(len(class_names)))
    cm = confusion_matrix(y_true, y_pred, labels=labels)
    plt.figure(figsize=(10, 8))
    sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', xticklabels=class_names, yticklabels=class_names)
    plt.xlabel('Predicted Label')
    plt.ylabel('True Label')
    plt.title('Confusion Matrix')
    plt.savefig('confusion_matrix_pytorch.png')
    plt.show()


# --- 设备选择与 GPU 兼容性自检 ---

def _can_run_cuda_complex_abs() -> bool:
    """检查当前 CUDA 运行时能否执行复数张量的 abs（触发 NVRTC 内核编译）。"""
    try:
        if not torch.cuda.is_available():
            return False
        # 简单的复数算子测试：在 CUDA 上创建 complex64 并求模
        a = torch.randn(8, dtype=torch.complex64, device='cuda')
        _ = a.abs()
        return True
    except Exception as e:
        print(f"CUDA 复数算子自检失败，将回退到 CPU。原因: {e}")
        return False


def select_device(prefer_cuda: bool = True) -> torch.device:
    if prefer_cuda and _can_run_cuda_complex_abs():
        return torch.device('cuda')
    return torch.device('cpu')


if __name__ == '__main__':
    # --- 1. 配置参数 ---
    BASE_DATA_PATH = r"C:\Users\luda403\Desktop\数据"
    SAMPLE_LENGTH = 100000
    TEST_SPLIT_SIZE = 0.2

    CLASS_CONFIG = {
        'com': {'label': 0, 'dtype': 'float32'},
        'net': {'label': 1, 'dtype': 'float32'},
        'bfx': {'label': 2, 'dtype': 'float32'},
        'vga': {'label': 3, 'dtype': 'float32'}
    }

    print("开始从IQ文件加载和处理数据...")

    # 为避免数据泄露，先按文件划分，再各自处理
    Xiq_train_all, Xi_train_all, Xq_train_all, y_train_all = [], [], [], []
    Xiq_test_all, Xi_test_all, Xq_test_all, y_test_all = [], [], [], []
    class_names = list(CLASS_CONFIG.keys())

    for class_name, config in CLASS_CONFIG.items():
        folder_path = os.path.join(BASE_DATA_PATH, class_name)
        iq_files = glob.glob(os.path.join(folder_path, '**', '*.iq'), recursive=True)
        if not iq_files:
            print(f"警告: 在 '{folder_path}' 及其所有子文件夹中未找到任何 .iq 文件。")
            continue
        train_files, test_files = train_test_split(iq_files, test_size=TEST_SPLIT_SIZE, random_state=42)

        print(f"处理类别 '{class_name}' (训练集)...")
        X_iq_tr, X_i_tr, X_q_tr, y_tr = load_and_process_iq_files_for_aem(train_files, config['label'], SAMPLE_LENGTH,
                                                                           config['dtype'])
        if X_iq_tr is not None:
            Xiq_train_all.append(X_iq_tr); Xi_train_all.append(X_i_tr); Xq_train_all.append(X_q_tr); y_train_all.append(y_tr)

        print(f"处理类别 '{class_name}' (测试集)...")
        X_iq_te, X_i_te, X_q_te, y_te = load_and_process_iq_files_for_aem(test_files, config['label'], SAMPLE_LENGTH,
                                                                          config['dtype'])
        if X_iq_te is not None:
            Xiq_test_all.append(X_iq_te); Xi_test_all.append(X_i_te); Xq_test_all.append(X_q_te); y_test_all.append(y_te)

    if not Xiq_train_all or not Xiq_test_all:
        print("\n错误：未能从指定路径加载足够的训练数据或测试数据。")
        print(f"请检查BASE_DATA_PATH ('{BASE_DATA_PATH}') 和子文件夹结构是否正确。")
        raise SystemExit(1)

    # 拼接
    Xiq_train = np.concatenate(Xiq_train_all, axis=0)
    Xi_train = np.concatenate(Xi_train_all, axis=0)
    Xq_train = np.concatenate(Xq_train_all, axis=0)
    y_train = np.concatenate(y_train_all, axis=0)

    Xiq_test = np.concatenate(Xiq_test_all, axis=0)
    Xi_test = np.concatenate(Xi_test_all, axis=0)
    Xq_test = np.concatenate(Xq_test_all, axis=0)
    y_test = np.concatenate(y_test_all, axis=0)

    # --- 3. 准备 DataLoader：四元素样本 (x_iq, x_i, x_q, y) ---
    # 直接转换为 tensor，保持 (N,C,L) 形状
    Xiq_train_t = torch.from_numpy(Xiq_train).float()
    Xi_train_t = torch.from_numpy(Xi_train).float()
    Xq_train_t = torch.from_numpy(Xq_train).float()
    y_train_t = torch.from_numpy(y_train).long()

    Xiq_test_t = torch.from_numpy(Xiq_test).float()
    Xi_test_t = torch.from_numpy(Xi_test).float()
    Xq_test_t = torch.from_numpy(Xq_test).float()
    y_test_t = torch.from_numpy(y_test).long()

    train_dataset = TensorDataset(Xiq_train_t, Xi_train_t, Xq_train_t, y_train_t)
    test_dataset = TensorDataset(Xiq_test_t, Xi_test_t, Xq_test_t, y_test_t)

    train_loader = DataLoader(dataset=train_dataset, batch_size=8, shuffle=True)
    test_loader = DataLoader(dataset=test_dataset, batch_size=8, shuffle=False)

    # --- 4. 训练模型 ---
    device = select_device(prefer_cuda=True)
    print(f"将使用设备: {device}")
    model = AEM_4Feat_NormAmp(num_classes=4).to(device)
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.Adam(model.parameters(), lr=0.003)

    print("开始训练PyTorch模型...")
    for epoch in range(10):
        model.train()
        for i, (x_iq, x_i, x_q, labels) in enumerate(train_loader):
            x_iq = x_iq.to(device)
            x_i = x_i.to(device)
            x_q = x_q.to(device)
            labels = labels.to(device)

            outputs = model(x_iq, x_i, x_q)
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
        for x_iq, x_i, x_q, labels in test_loader:
            x_iq = x_iq.to(device)
            x_i = x_i.to(device)
            x_q = x_q.to(device)
            labels = labels.to(device)

            outputs = model(x_iq, x_i, x_q)
            _, predicted = torch.max(outputs.data, 1)
            all_preds.extend(predicted.cpu().numpy())
            all_labels.extend(labels.cpu().numpy())

    accuracy = accuracy_score(all_labels, all_preds)
    print(f'测试集准确率: {100 * accuracy:.2f} %')

    # 混淆矩阵
    def plot_confusion_matrix_local(y_true, y_pred, class_names):
        # 使用固定标签次序，避免某些类别缺失导致维度不一致
        labels = list(range(len(class_names)))
        cm = confusion_matrix(y_true, y_pred, labels=labels)
        plt.figure(figsize=(10, 8))
        sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', xticklabels=class_names, yticklabels=class_names)
        plt.xlabel('Predicted Label')
        plt.ylabel('True Label')
        plt.title('Confusion Matrix')
        plt.savefig('confusion_matrix_pytorch_aem.png')
        plt.show()

    plot_confusion_matrix_local(all_labels, all_preds, class_names)

    # --- 6. 保存模型 ---
    MODEL_SAVE_PATH = '1017model4-AEM.pth'
    torch.save(model.state_dict(), MODEL_SAVE_PATH)
    print(f"模型已保存至: {MODEL_SAVE_PATH}")