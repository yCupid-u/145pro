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

class CNN1D(nn.Module):
    def __init__(self, num_classes):
        super(CNN1D, self).__init__()
        self.layer1 = nn.Sequential(nn.Conv1d(1, 32, 5), nn.BatchNorm1d(32), nn.ReLU(), nn.MaxPool1d(2))
        self.layer2 = nn.Sequential(nn.Conv1d(32, 64, 5), nn.BatchNorm1d(64), nn.ReLU(), nn.MaxPool1d(2))
        self.flatten = nn.Flatten()
        self.fc1 = nn.Linear(64 * 2497, 128)  # 注意：如果SAMPLE_LENGTH或模型结构改变，这里的2497可能需要调整
        self.relu = nn.ReLU()
        self.dropout = nn.Dropout(0.5)
        self.fc2 = nn.Linear(128, num_classes)

    def forward(self, x):
        out = self.layer1(x)
        out = self.layer2(out)
        out = self.flatten(out)
        out = self.fc1(out)
        out = self.relu(out)
        out = self.dropout(out)
        out = self.fc2(out)
        return out
