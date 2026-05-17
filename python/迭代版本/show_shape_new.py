# -*- coding: utf-8 -*-
import os
import numpy as np
import torch
import torch.nn as nn
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, confusion_matrix
from torch.utils.data import Dataset, DataLoader
from tqdm import tqdm
from collections import Counter
from torch.cuda.amp import GradScaler, autocast
from torch.optim.lr_scheduler import ReduceLROnPlateau

# --- 1. 全局设置与路径定义 ---
device = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")
print(f"信息: 正在使用 {device} 设备")
# 警告: PyTorch 版本可能与您的 GPU 不兼容。
# 请访问 https://pytorch.org/get-started/locally/ 获取适合您硬件的安装命令。

TRAIN_DATA_DIR = r'C:\Users\luda403\Desktop\8-14\训练'
TEST_DATA_DIR = r'C:\Users\luda403\Desktop\8-14\测试'
MODEL_SAVE_PATH = './my_final_model_v3.pt'  # 保存一个新版本的模型
CLASS_NAMES = {0: 'COM', 1: 'NET', 2: 'BFX', 3: 'VGA'}


# --- [新增] 数据增强模块 ---
class DataAugmentation:
    def __init__(self, noise_level=0.01):
        self.noise_level = noise_level

    def __call__(self, iq_data):
        if self.noise_level > 0 and np.random.rand() < 0.5:
            noise = np.random.randn(*iq_data.shape).astype(np.float32) * self.noise_level
            iq_data += noise
        return iq_data


# --- 2. 数据加载与数据集定义 ---
# --- 2. 数据加载与数据集定义 (修改后) ---
def load_data(data_dir: str) -> tuple:
    """
    修改后的函数:
    不再加载实际的 .npy 数据到内存中，
    而是只收集文件路径和标签。
    """
    file_paths = []
    labels = []
    print(f"信息: 开始从目录扫描文件路径: {data_dir}")
    for label_int in range(len(CLASS_NAMES)):
        label_dir = os.path.join(data_dir, str(label_int))
        if not os.path.isdir(label_dir):
            continue
        for file_name in os.listdir(label_dir):
            if file_name.endswith('.npy'):
                file_paths.append(os.path.join(label_dir, file_name))
                labels.append(label_int)

    print(f'\n信息: 文件扫描完成。找到了 {len(labels)} 个样本路径。')
    return file_paths, np.array(labels, dtype=np.int64)


class CustomDataset(Dataset):
    """
    修改后的数据集 V2:
    - 在 __getitem__ 中按需从磁盘加载单个 .npy 文件。
    - [新增] 处理 .npy 文件内部形状不一致的问题。
    """

    def __init__(self, file_paths, labels, transform=None, expected_length=10000):
        self.file_paths = file_paths
        self.labels = labels
        self.transform = transform
        self.expected_length = expected_length

    def __len__(self):
        return len(self.labels)

    def __getitem__(self, idx):
        file_path = self.file_paths[idx]
        label = self.labels[idx]

        try:
            data = np.load(file_path).astype(np.float32)

            # --- CORE FIX STARTS HERE ---
            # 1. 如果数据有多余的维度 (e.g., shape is (N, 1, 10000)), 只取第一个样本。
            if data.ndim > 2 and data.shape[0] > 1:
                data = data[0]  # 从 (N, 1, 10000) 变为 (1, 10000)

            # 2. 移除所有 size 为 1 的维度，然后重新添加 'channel' 维度。
            # 这会将 (1, 10000) 或 (10000,) 都统一为 (1, 10000)
            data = np.squeeze(data)  # 变为 (10000,)

            # 3. 确保长度一致 (截断或填充)
            if len(data) > self.expected_length:
                data = data[:self.expected_length]  # 截断
            elif len(data) < self.expected_length:
                # 填充
                padding = np.zeros(self.expected_length - len(data), dtype=np.float32)
                data = np.concatenate((data, padding))

            data = np.expand_dims(data, axis=0)  # 重新添加 channel 维度, 变为 (1, 10000)
            # --- CORE FIX ENDS HERE ---

        except Exception as e:
            print(f"Error loading or processing file {file_path}: {e}")
            # 返回一个正确形状的零张量
            data = np.zeros((1, self.expected_length), dtype=np.float32)

        if self.transform:
            data = self.transform(data)

        if not np.isfinite(data).all():
            print(f"Warning: Data from {file_path} contains NaN/Inf. Replacing with zeros.")
            data = np.nan_to_num(data, nan=0.0, posinf=0.0, neginf=0.0)

        # The final tensor must be returned without the batch dimension.
        # DataLoader will add it. Shape should be (channels, length).
        return torch.from_numpy(data.copy()).float(), torch.tensor(label, dtype=torch.long)
# --- 3. 模型定义 ---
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
    def __init__(self, in_channels=1, num_class=4, dropout_rate=0.7):
        super(Model, self).__init__()
        self.c = 8
        self.features = nn.Sequential(
            nn.Conv1d(in_channels, self.c, kernel_size=7, stride=2, padding=3), IBNBottleneck1D(self.c, self.c),
            nn.MaxPool1d(3, 2, 1), nn.Dropout1d(0.3),
            Bottlrneck(self.c, self.c, self.c, False), IBNBottleneck1D(self.c, self.c),
            Bottlrneck(self.c, self.c, self.c, False), nn.Dropout1d(0.3),
            Bottlrneck(self.c, self.c * 2, self.c * 2, True), IBNBottleneck1D(self.c * 2, self.c * 2),
            Bottlrneck(self.c * 2, self.c * 2, self.c * 2, False), nn.Dropout1d(0.4),
            Bottlrneck(self.c * 2, self.c * 4, self.c * 4, True), Bottlrneck(self.c * 4, self.c * 4, self.c * 4, False),
            nn.Dropout1d(0.4),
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


# --- 4. 训练与评估逻辑 ---
def train_step(model, dataloader, criterion, optimizer, scaler, device):
    model.train()
    total_loss, total_acc = 0.0, 0.0
    loop = tqdm(dataloader, leave=True, desc="训练中")
    for X, y in loop:
        X, y = X.to(device), y.to(device)
        with autocast():
            pred = model(X)
            loss = criterion(pred, y)
        if torch.isnan(loss):
            print(f"警告: 检测到损失值为NaN。跳过此批次。")
            continue
        optimizer.zero_grad()
        scaler.scale(loss).backward()
        scaler.unscale_(optimizer)
        torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
        scaler.step(optimizer)
        scaler.update()
        acc = (pred.argmax(1) == y).float().mean().item()
        total_loss += loss.item()
        total_acc += acc
        loop.set_postfix(loss=loss.item(), acc=acc)
    return total_loss / len(dataloader), total_acc / len(dataloader)


def valid_step(model, dataloader, device):
    model.eval()
    all_preds, all_labels = [], []
    with torch.no_grad():
        for X, y in dataloader:
            X, y = X.to(device), y.to(device)
            with autocast():
                pred = model(X)
            all_preds.extend(pred.argmax(1).cpu().numpy())
            all_labels.extend(y.cpu().numpy())
    return accuracy_score(all_labels, all_preds)


# --- 5. 主训练与验证流程 ---
def train_and_validate():
    config = {
        'num_epochs': 50,
        'batch_size': 64,
        'lr': 5e-5,
        'early_stopping_patience': 10,
        'weight_decay': 5e-4
    }
    all_data, all_labels = load_data(TRAIN_DATA_DIR)
    if len(all_labels) == 0:
        print("\n错误: 没有加载到任何训练数据。程序退出。")
        return

    print("\n--- 训练数据类别分布 ---")
    label_counts = Counter(all_labels)
    for label_int, count in sorted(label_counts.items()):
        print(f" -> 类别 '{CLASS_NAMES.get(label_int, '未知')}' ({label_int}): {count} 个样本")

    train_data, val_data, train_labels, val_labels = train_test_split(
        all_data, all_labels, test_size=0.2, random_state=42, stratify=all_labels
    )

    augmentation = DataAugmentation(noise_level=0.005)
    train_dataset = CustomDataset(train_data, train_labels, transform=augmentation)
    val_dataset = CustomDataset(val_data, val_labels, transform=None)

    # [重要修正] 在Windows上, num_workers必须设置为0以避免多进程初始化问题。
    # 这会使数据加载变慢，但是可以保证程序正常运行。
    train_loader = DataLoader(train_dataset, batch_size=config['batch_size'], shuffle=True, num_workers=0,
                              pin_memory=True)
    val_loader = DataLoader(val_dataset, batch_size=config['batch_size'], shuffle=False, num_workers=0, pin_memory=True)

    model = Model(num_class=len(CLASS_NAMES)).to(device)

    class_counts = np.bincount(all_labels)
    class_weights = 1. / torch.tensor(class_counts, dtype=torch.float)
    class_weights = class_weights / class_weights.sum()
    class_weights = class_weights.to(device)
    print(f"\n使用的类别权重: {class_weights.cpu().numpy()}")

    optimizer = torch.optim.Adam(model.parameters(), lr=config['lr'], weight_decay=config['weight_decay'])
    criterion = nn.CrossEntropyLoss(weight=class_weights)
    scaler = GradScaler()
    scheduler = ReduceLROnPlateau(optimizer, mode='max', factor=0.2, patience=3, verbose=True)

    best_val_acc, patience_counter = 0.0, 0
    print("\n--- 开始模型训练 ---")
    for epoch in range(config['num_epochs']):
        print(f"\n周期 {epoch + 1}/{config['num_epochs']}")
        train_loss, train_acc = train_step(model, train_loader, criterion, optimizer, scaler, device)
        if np.isnan(train_loss):
            print("因损失值为NaN，训练失败。")
            break
        val_acc = valid_step(model, val_loader, device)
        scheduler.step(val_acc)
        print(f"  -> 训练损失: {train_loss:.4f}, 训练准确率: {train_acc:.4f}")
        print(f"  -> 验证准确率: {val_acc:.4f}")

        if val_acc > best_val_acc:
            best_val_acc = val_acc
            patience_counter = 0
            torch.save(model.state_dict(), MODEL_SAVE_PATH)
            print(f"  -> ✅ 新的最佳验证准确率: {best_val_acc:.4f}。模型已保存。")
        else:
            patience_counter += 1
            print(f"  -> 验证准确率未提升。耐心值: {patience_counter}/{config['early_stopping_patience']}")

        if patience_counter >= config['early_stopping_patience']:
            print(f"\n信息: 在 {epoch + 1} 个周期后触发早停。")
            break

    print(f"\n✅ 训练结束！最佳验证准确率: {best_val_acc:.4f}")


# --- 6. 测试模型函数 ---
def test_model_on_npy_data(model_path, test_dir):
    print(f"\n--- 开始在预处理的NPY数据上进行最终测试，来源: {test_dir} ---")
    if not os.path.exists(model_path):
        print(f"错误: 在 '{model_path}' 未找到模型文件。无法运行测试。")
        return
    if not os.path.isdir(test_dir):
        print(f"错误: 测试数据目录 '{test_dir}' 不存在。")
        return
    test_data, test_labels = load_data(test_dir)
    if len(test_labels) == 0:
        print("警告: 未加载任何测试数据。跳过测试。")
        return
    test_dataset = CustomDataset(test_data, test_labels)
    # [重要修正] 同样将测试加载器设置为 num_workers=0
    test_loader = DataLoader(test_dataset, batch_size=128, shuffle=False, num_workers=0)
    model = Model(num_class=len(CLASS_NAMES)).to(device)
    try:
        model.load_state_dict(torch.load(model_path, map_location=device))
        model.eval()
        print("信息: 模型加载成功，准备测试。")
    except Exception as e:
        print(f"错误: 加载模型失败。{e}")
        return
    all_preds = []
    all_labels = []
    with torch.no_grad():
        for X, y in tqdm(test_loader, desc="测试中"):
            X = X.to(device)
            with autocast():
                pred = model(X)
            all_preds.extend(pred.argmax(1).cpu().numpy())
            all_labels.extend(y.numpy())
    accuracy = accuracy_score(all_labels, all_preds)
    cm = confusion_matrix(all_labels, all_preds)
    class_labels = [CLASS_NAMES[i] for i in sorted(CLASS_NAMES.keys())]
    print("\n--- 测试总结 ---")
    print(f"测试集总体准确率: {accuracy:.4f} ({accuracy * 100:.2f}%)")
    print("\n--- 混淆矩阵 ---")
    header = f'{"":<10}' + ' | '.join([f'{label:^8}' for label in class_labels])
    print(header)
    print('-' * len(header))
    for i, true_label in enumerate(class_labels):
        row_str = f'{true_label:<10}'
        for j in range(len(class_labels)):
            row_str += f' | {cm[i, j]:^8}'
        print(row_str)
    print("\n(行: 真实标签, 列: 预测标签)")


# --- 7. 程序入口 ---
if __name__ == '__main__':
    train_and_validate()
    test_model_on_npy_data(
        model_path=MODEL_SAVE_PATH,
        test_dir=TEST_DATA_DIR
    )