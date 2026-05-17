# -*- coding: utf-8 -*-
import os
import numpy as np
import torch
import torch.nn as nn
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, confusion_matrix
from torch.utils.data import Dataset, DataLoader
from tqdm import tqdm

# --- 1. 全局设置与路径定义 ---

# 检查是否有可用的GPU (CUDA)，否则使用CPU
device = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")
print(f"INFO: Using {device} device")


# 定义项目路径、训练数据、测试数据和最终模型的保存路径
# 请确保这些路径在你的计算机上是正确的
TRAIN_DATA_DIR = r'C:\Users\luda403\Desktop\91训练测试\训练'
TEST_DATA_DIR = r'C:\Users\luda403\Desktop\91训练测试\测试'
# ========== 修改后的代码：模型将保存在脚本所在的当前文件夹下 ==========
MODEL_SAVE_PATH = '../model/newc4class.pt'


# --- 2. 数据加载与数据集定义 ---

def load_data(data_dir: str) -> tuple:
    """从指定目录加载数据和标签。"""
    all_data = []
    labels = []
    print(f"INFO: Starting to load data from directory: {data_dir}")

    for label_int in range(4):
        label = str(label_int)
        label_dir = os.path.join(data_dir, label)
        if not os.path.isdir(label_dir):
            print(f"WARNING: Directory {label_dir} does not exist, skipping.")
            continue

        files_in_dir = [f for f in os.listdir(label_dir) if f.endswith('.npy')]
        print(f"INFO: Found {len(files_in_dir)} files in directory '{label}'")
        for file_name in files_in_dir:
            file_path = os.path.join(label_dir, file_name)
            try:
                loaded_npy = np.load(file_path)
                if loaded_npy.size == 0:
                    print(f"WARNING: Skipping empty file {file_name}")
                    continue

                if loaded_npy.ndim >= 2:
                    all_data.extend(loaded_npy.astype(np.float32))
                    labels.extend([label_int] * loaded_npy.shape[0])
                elif loaded_npy.ndim == 1:
                    all_data.append(loaded_npy.astype(np.float32))
                    labels.append(label_int)
            except Exception as e:
                print(f"ERROR: Could not load or process file {file_path}. Reason: {e}")

    labels_np = np.array(labels, dtype=np.int64)
    print(f'\nINFO: Data loading complete. Total samples: {len(all_data)}')
    if len(labels_np) > 0:
        unique_labels, counts = np.unique(labels_np, return_counts=True)
        print('INFO: Sample distribution per class:')
        for i, count in zip(unique_labels, counts):
            print(f'  - Class {i}: {count} samples')
    else:
        print("WARNING: No samples were loaded.")
    return all_data, labels_np


class CustomDataset(Dataset):
    """自定义PyTorch数据集。"""

    def __init__(self, all_data_list, labels, max_length=10000):
        self.all_data = all_data_list
        self.labels = labels
        self.max_length = max_length

    def __len__(self):
        return len(self.labels)

    def __getitem__(self, idx):
        data = self.all_data[idx]
        label = self.labels[idx]

        if data.ndim > 1:
            data = data.flatten()

        current_length = len(data)
        if current_length > self.max_length:
            data = data[:self.max_length]
        elif current_length < self.max_length:
            padding = np.zeros(self.max_length - current_length, dtype=np.float32)
            data = np.concatenate([data, padding])

        data_tensor = torch.from_numpy(data).float().unsqueeze(0)
        label_tensor = torch.tensor(label, dtype=torch.long)
        return data_tensor, label_tensor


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


# --- 4. 训练与评估逻辑 ---

def train_step(model, dataloader, criterion, optimizer, device):
    model.train()
    total_loss, total_acc = 0.0, 0.0
    loop = tqdm(dataloader, leave=True, desc="Training")
    for X, y in loop:
        X, y = X.to(device), y.to(device)
        pred = model(X)
        loss = criterion(pred, y)
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()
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
            pred = model(X)
            all_preds.extend(pred.argmax(1).cpu().numpy())
            all_labels.extend(y.cpu().numpy())
    return {
        "accuracy": accuracy_score(all_labels, all_preds),
        "precision": precision_score(all_labels, all_preds, average='weighted', zero_division=0),
        "recall": recall_score(all_labels, all_preds, average='weighted', zero_division=0),
        "f1_score": f1_score(all_labels, all_preds, average='weighted', zero_division=0),
        "all_preds": all_preds, "all_labels": all_labels
    }


def print_report(y_true, y_pred, classes, title):
    print(f"\n--- {title} ---")
    cm = confusion_matrix(y_true, y_pred, labels=range(len(classes)))
    print("Confusion Matrix:\n", cm)
    print("\nDetailed Classification Report:")
    for i, class_name in enumerate(classes):
        tp = cm[i, i]
        fp = cm[:, i].sum() - tp
        fn = cm[i, :].sum() - tp
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0
        print(f"  - Class {class_name}:\tPrecision: {precision:.4f}, Recall: {recall:.4f}")


# --- 5. 主流程：训练与验证 ---

def train_and_validate():
    """主函数：执行数据加载、模型训练、验证和保存"""
    config = {
        'num_epochs': 50, 'batch_size': 64, 'lr': 0.001, 'weight_decay': 1e-4,
        'random_seed': 42, 'early_stopping_patience': 5, 'dropout_rate': 0.3
    }
    torch.manual_seed(config['random_seed'])
    np.random.seed(config['random_seed'])

    all_data, all_labels = load_data(TRAIN_DATA_DIR)
    if len(all_labels) == 0:
        print("\nERROR: No data loaded. Exiting program.")
        return

    train_data, val_data, train_labels, val_labels = train_test_split(
        all_data, all_labels, test_size=0.2, random_state=config['random_seed'], stratify=all_labels
    )
    print(f"\nINFO: Training set size: {len(train_data)}")
    print(f"INFO: Validation set size: {len(val_data)}")

    train_loader = DataLoader(CustomDataset(train_data, train_labels), batch_size=config['batch_size'], shuffle=True)
    val_loader = DataLoader(CustomDataset(val_data, val_labels), batch_size=config['batch_size'], shuffle=False)

    model = Model(num_class=4, dropout_rate=config['dropout_rate']).to(device)
    model.load_state_dict(torch.load(r"D:\WorkSpace\145\projectPY\共享\中\model\my_final_model.pt"))
    optimizer = torch.optim.Adam(model.parameters(), lr=config['lr'], weight_decay=config['weight_decay'])
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode='max', factor=0.5, patience=3)
    criterion = nn.CrossEntropyLoss()

    best_val_acc = 0.0
    patience_counter = 0

    print("\n--- Starting Model Training ---")
    for epoch in range(config['num_epochs']):
        print(f"\nEpoch {epoch + 1}/{config['num_epochs']}")
        train_loss, train_acc = train_step(model, train_loader, criterion, optimizer, device)
        val_metrics = valid_step(model, val_loader, device)
        val_acc = val_metrics['accuracy']

        print(f"  -> Train Loss: {train_loss:.4f}, Train Accuracy: {train_acc:.4f}")
        print(f"  -> Val Accuracy: {val_acc:.4f}, Val F1-Score: {val_metrics['f1_score']:.4f}")

        scheduler.step(val_acc)

        if val_acc > best_val_acc:
            best_val_acc = val_acc
            patience_counter = 0

            # Since MODEL_SAVE_PATH is now just a filename, this is no longer
            # strictly necessary, but it's good practice and does no harm.
            model_dir = os.path.dirname(MODEL_SAVE_PATH)
            if model_dir:  # Only create if directory is specified
                os.makedirs(model_dir, exist_ok=True)

            torch.save(model.state_dict(), MODEL_SAVE_PATH)
            print(f"  -> ✅ New best validation accuracy: {best_val_acc:.4f}. Model saved to {MODEL_SAVE_PATH}")
        else:
            patience_counter += 1
            print(
                f"  -> Validation accuracy did not improve. Patience: {patience_counter}/{config['early_stopping_patience']}")

        if patience_counter >= config['early_stopping_patience']:
            print(f"\nINFO: Early stopping triggered after {epoch + 1} epochs.")
            break

    print(f"\n✅ Training finished! Best validation accuracy: {best_val_acc:.4f}")


# --- 6. 独立的测试函数 ---

def test_final_model(model_path: str, test_data_dir: str, batch_size=32):
    """加载最终模型并在独立的测试集上进行评估"""
    print("\n--- Starting Final Model Testing ---")
    if not os.path.exists(model_path):
        print(f"ERROR: Model file not found at {model_path}. Please run training first.")
        return

    test_data, test_labels = load_data(test_data_dir)
    if len(test_labels) == 0:
        print("WARNING: Test data is empty. Cannot perform testing.")
        return

    test_loader = DataLoader(CustomDataset(test_data, test_labels), batch_size=batch_size, shuffle=False)
    test_model = Model(num_class=4).to(device)
    test_model.load_state_dict(torch.load(model_path, map_location=device))

    print("INFO: Evaluating on the test set...")
    test_metrics = valid_step(test_model, test_loader, device)

    # print("\n--- Final Model Test Results ---")
    print(f"  Accuracy:  {test_metrics['accuracy']:.4f}")
    print(f"  Precision: {test_metrics['precision']:.4f} (weighted)")
    print(f"  Recall:    {test_metrics['recall']:.4f} (weighted)")
    print(f"  F1-Score:  {test_metrics['f1_score']:.4f} (weighted)")

    print_report(test_metrics['all_labels'], test_metrics['all_preds'], ['0', '1', '2', '3'],
                 "Final Test Set Performance")


# --- 7. 程序入口 ---

if __name__ == '__main__':
    # train_and_validate()
    test_final_model(model_path=MODEL_SAVE_PATH, test_data_dir=TEST_DATA_DIR)