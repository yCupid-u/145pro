import torch
import torch.nn as nn
import torch.nn.functional as F
import math

# --- 1. & 2. 基础模块 (与之前的模型完全相同) ---

class AEM_ChannelAttention(nn.Module):
    """(AEM) 通道注意力模块"""
    def __init__(self, in_planes, ratio=8):
        super(AEM_ChannelAttention, self).__init__()
        self.avg_pool = nn.AdaptiveAvgPool1d(1)
        self.max_pool = nn.AdaptiveMaxPool1d(1)
        self.fc = nn.Sequential(
            nn.Conv1d(in_planes, in_planes // ratio, 1, bias=False),
            nn.ReLU(),
            nn.Conv1d(in_planes // ratio, in_planes, 1, bias=False)
        )
        self.sigmoid = nn.Sigmoid()
    def forward(self, x):
        avg_out = self.fc(self.avg_pool(x))
        max_out = self.fc(self.max_pool(x))
        out = avg_out + max_out
        return self.sigmoid(out)

class AEM_SpatialAttention(nn.Module):
    """(AEM) 空间注意力模块"""
    def __init__(self, kernel_size=7):
        super(AEM_SpatialAttention, self).__init__()
        padding = 3 if kernel_size == 7 else 1
        self.conv1 = nn.Conv1d(2, 1, kernel_size, padding=padding, bias=False)
        self.sigmoid = nn.Sigmoid()
    def forward(self, x):
        avg_out = torch.mean(x, dim=1, keepdim=True)
        max_out, _ = torch.max(x, dim=1, keepdim=True)
        x_cat = torch.cat([avg_out, max_out], dim=1)
        out = self.conv1(x_cat)
        return self.sigmoid(out)

class AEM_CBAMBlock(nn.Module):
    """(AEM) CBAM 模块"""
    def __init__(self, channel, reduction=8, kernel_size=7):
        super(AEM_CBAMBlock, self).__init__()
        self.channel_attention = AEM_ChannelAttention(channel, reduction)
        self.spatial_attention = AEM_SpatialAttention(kernel_size)
    def forward(self, x):
        x = x * self.channel_attention(x)
        x = x * self.spatial_attention(x)
        return x

class AEM_EfficientDconvBlock(nn.Module):
    """(AEM) 采用深度可分离卷积的高效膨胀卷积块"""
    def __init__(self, in_channels, out_channels, dilation=1):
        super().__init__()
        self.depthwise_conv = nn.Conv1d(
            in_channels, in_channels, kernel_size=3,
            padding=dilation, dilation=dilation, groups=in_channels, bias=False
        )
        self.pointwise_conv = nn.Conv1d(in_channels, out_channels, kernel_size=1, bias=False)
        self.bn = nn.BatchNorm1d(out_channels)
        self.attention = AEM_CBAMBlock(out_channels)
        self.shortcut = nn.Conv1d(in_channels, out_channels, 1, bias=False) if in_channels != out_channels else None
    def forward(self, x):
        residual = self.shortcut(x) if self.shortcut else x
        out = self.depthwise_conv(x)
        out = self.pointwise_conv(out)
        out = F.gelu(self.bn(out))
        out = self.attention(out)
        return out + residual

class AEM_MFEM(nn.Module):
    """(AEM) 简化的多尺度特征提取模块"""
    def __init__(self, in_channels, out_channels):
        super().__init__()
        self.dconv1 = AEM_EfficientDconvBlock(in_channels, out_channels, dilation=1)
        self.dconv2 = AEM_EfficientDconvBlock(in_channels, out_channels, dilation=2)
        self.dconv3 = AEM_EfficientDconvBlock(in_channels, out_channels, dilation=4)
        self.fusion = nn.Sequential(
            nn.Conv1d(out_channels * 3, out_channels, 1, bias=False),
            nn.BatchNorm1d(out_channels),
            nn.ReLU(inplace=True)
        )
        self.weights = nn.Parameter(torch.ones(3))
    def forward(self, x):
        softmax_weights = torch.softmax(self.weights, dim=0)
        f1 = self.dconv1(x) * softmax_weights[0]
        f2 = self.dconv2(x) * softmax_weights[1]
        f3 = self.dconv3(x) * softmax_weights[2]
        fused = self.fusion(torch.cat([f1, f2, f3], dim=1))
        return fused

# --- 3. AEM 主网络模型定义 ---

class AEM_4Feat_NormAmp(nn.Module):
    """
    (AEM) 四深度特征模型 (I, Q, FFT, 归一化幅度)
    """
    def __init__(self, num_classes=4):
        super().__init__()
        cnn_channels = 64
        lstm_dim = 128

        # --- 【核心修改】 ---
        # 1. 定义四个并行的深度特征提取分支
        self.mfem_i = AEM_MFEM(1, cnn_channels)
        self.mfem_q = AEM_MFEM(1, cnn_channels)
        self.mfem_fft = AEM_MFEM(2, cnn_channels)
        # 2. 新增一个分支，专门处理归一化幅度
        self.mfem_norm_amp = AEM_MFEM(1, cnn_channels)
        # ---------------------

        self.feature_fusion = nn.Sequential(
            nn.Conv1d(cnn_channels * 4, lstm_dim, 1),
            nn.BatchNorm1d(lstm_dim), nn.ReLU(inplace=True), nn.Dropout1d(0.2)
        )

        self.lstm = nn.LSTM(
            input_size=lstm_dim, hidden_size=lstm_dim, num_layers=1,
            batch_first=True, bidirectional=True, dropout=0.0
        )
        self.classifier = nn.Sequential(
            nn.Linear(lstm_dim * 2, 128),
            nn.ReLU(inplace=True),
            nn.Dropout(0.3),
            nn.Linear(128, num_classes)
        )
        self._initialize_weights()

    def _initialize_weights(self):
        for m in self.modules():
            if isinstance(m, (nn.Conv1d, nn.Linear)):
                nn.init.kaiming_normal_(m.weight, mode='fan_out', nonlinearity='relu')
                if m.bias is not None: nn.init.constant_(m.bias, 0)
            elif isinstance(m, nn.BatchNorm1d):
                nn.init.constant_(m.weight, 1); nn.init.constant_(m.bias, 0)

    def forward(self, x, x1, x2):
        if x.dim() == 4: x = x.squeeze(1)

        # --- 步骤 1: 提取前三个深度特征 (I, Q, FFT) ---
        feat_i = self.mfem_i(x1)
        feat_q = self.mfem_q(x2)
        complex_x = torch.view_as_complex(x.permute(0, 2, 1).contiguous())
        fft_x = torch.fft.fft(complex_x, dim=1)
        magnitude = fft_x.abs()
        phase = torch.angle(fft_x)
        x_fft = torch.stack([torch.log1p(magnitude), phase], dim=1)
        feat_fft = self.mfem_fft(x_fft)

        # --- 步骤 2: 【核心修改】计算并提取第四个深度特征 (归一化幅度) ---
        # 1. 计算归一化幅度序列
        normalized_magnitude = magnitude / (torch.mean(magnitude, dim=1, keepdim=True) + 1e-8)
        # 2. 增加通道维度，以符合MFEM输入格式 (N, 1, L)
        normalized_magnitude_seq = normalized_magnitude.unsqueeze(1)
        # 3. 送入新的MFEM分支
        feat_norm_amp = self.mfem_norm_amp(normalized_magnitude_seq)
        # ----------------------------------------------------------------

        # --- 步骤 3: 融合四个深度特征并分类 ---
        fused_feat = torch.cat([feat_i, feat_q, feat_fft, feat_norm_amp], dim=1)
        fused_feat = self.feature_fusion(fused_feat)

        lstm_in = fused_feat.permute(0, 2, 1)
        lstm_out, _ = self.lstm(lstm_in)
        lstm_final = lstm_out[:, -1, :]
        output = self.classifier(lstm_final)
        return output


if __name__ == "__main__":
    # --- 4. 训练模型 ---
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print(f"将使用设备: {device}")
    model = AEM_4Feat_NormAmp().to(device)  # 动态设置类别数
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.Adam(model.parameters(), lr=0.003)