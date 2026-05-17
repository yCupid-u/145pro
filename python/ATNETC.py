import math
import torch.nn.functional as F
from torch.nn.utils import weight_norm

import torch
import torch.nn as nn


class Generator(nn.Module):
    def __init__(self, input_nc, output_nc, n_residual_blocks=5):
        super(Generator, self).__init__()
        features = 8
        kernel_size = 3
        padding = 1
        # Initial convolution block
        head = [Dynamic_conv1d(input_nc, features, kernel_size=3, stride=1),
                nn.BatchNorm1d(features),
                nn.PReLU()]
        # Downsampling
        in_features = features
        out_features = features * 2
        l = []
        r = []
        mid = []
        for _ in range(2):
            l += [Dynamic_conv1d(in_features, out_features, 3, stride=2, padding=1, dilation=2),
                  nn.BatchNorm1d(out_features),
                  nn.PReLU()]
            in_features = out_features
            out_features = in_features * 2
        # TIME blocks
        mid += [TIME_Conv(in_features, in_features, kernel_size=kernel_size, stride=1,
                          dropout=0.2, num_layers=n_residual_blocks)]

        # Upsampling
        out_features = in_features // 2
        for _ in range(2):
            r += [nn.ConvTranspose1d(in_features, out_features, 3, stride=2, padding=1, output_padding=1),
                  nn.BatchNorm1d(out_features),
                  nn.PReLU()]
            in_features = out_features
            out_features = in_features // 2

        # Output layer
        r += [Dynamic_conv1d(features, 1,
                             kernel_size=kernel_size, padding=5, bias=False),
              nn.Tanh()]
        self.model = nn.Sequential(*head, *l, *mid, *r)

    def forward(self, x):
        return self.model(x)


class Dynamic_conv1d(nn.Module):
    def __init__(self, in_planes, out_planes, kernel_size, ratio=0.25, stride=1, padding=0, dilation=1, groups=1,
                 bias=True, K=4, temperature=34, init_weight=True):
        super(Dynamic_conv1d, self).__init__()
        assert in_planes % groups == 0
        self.in_planes = in_planes
        self.out_planes = out_planes
        self.kernel_size = kernel_size
        self.stride = stride
        self.padding = padding
        self.dilation = dilation
        self.groups = groups
        self.bias = bias
        self.K = K
        self.attention = attention1d(in_planes, ratio, K, temperature)

        self.weight = nn.Parameter(torch.randn(K, out_planes, in_planes // groups, kernel_size), requires_grad=True)
        if bias:
            self.bias = nn.Parameter(torch.zeros(K, out_planes))
        else:
            self.bias = None
        if init_weight:
            self._initialize_weights()

        # TODO 初始化

    def _initialize_weights(self):
        for i in range(self.K):
            nn.init.kaiming_uniform_(self.weight[i])

    def update_temperature(self):
        self.attention.update_temperature()

    def forward(self, x):  # 将batch视作维度变量，进行组卷积，因为组卷积的权重是不同的，动态卷积的权重也是不同的
        softmax_attention = self.attention(x)
        batch_size, in_planes, height = x.size()
        x = x.view(1, -1, height, )  # 变化成一个维度进行组卷积
        weight = self.weight.view(self.K, -1)

        # 动态卷积的权重的生成， 生成的是batch_size个卷积参数（每个参数不同）
        aggregate_weight = torch.mm(softmax_attention, weight).view(batch_size * self.out_planes,
                                                                    self.in_planes // self.groups, self.kernel_size, )
        if self.bias is not None:
            aggregate_bias = torch.mm(softmax_attention, self.bias).view(-1)
            output = F.conv1d(x, weight=aggregate_weight, bias=aggregate_bias, stride=self.stride, padding=self.padding,
                              dilation=self.dilation, groups=self.groups * batch_size)
        else:
            output = F.conv1d(x, weight=aggregate_weight, bias=None, stride=self.stride, padding=self.padding,
                              dilation=self.dilation, groups=self.groups * batch_size)

        output = output.view(batch_size, self.out_planes, output.size(-1))
        return output


class attention1d(nn.Module):
    def __init__(self, in_planes, ratios, K, temperature, init_weight=True):
        super(attention1d, self).__init__()
        assert temperature % 3 == 1
        self.avgpool = nn.AdaptiveAvgPool1d(1)
        if in_planes != 3:
            hidden_planes = int(in_planes * ratios) + 1
        else:
            hidden_planes = K
        self.fc1 = nn.Conv1d(in_planes, hidden_planes, 1, bias=False)
        # self.bn = nn.BatchNorm2d(hidden_planes)
        self.fc2 = nn.Conv1d(hidden_planes, K, 1, bias=True)
        self.temperature = temperature
        if init_weight:
            self._initialize_weights()

    def _initialize_weights(self):
        for m in self.modules():
            if isinstance(m, nn.Conv1d):
                nn.init.kaiming_normal_(m.weight, mode='fan_out', nonlinearity='relu')
                if m.bias is not None:
                    nn.init.constant_(m.bias, 0)
            if isinstance(m, nn.BatchNorm2d):
                nn.init.constant_(m.weight, 1)
                nn.init.constant_(m.bias, 0)

    def update_temperature(self):
        if self.temperature != 1:
            self.temperature -= 3
            print('Change temperature to:', str(self.temperature))

    def forward(self, x):
        x = self.avgpool(x)
        x = self.fc1(x)
        x = F.relu(x)
        x = self.fc2(x).view(x.size(0), -1)
        return F.softmax(x / self.temperature, 1)


class Chomp1d(nn.Module):
    def __init__(self, chomp_size):
        super(Chomp1d, self).__init__()
        self.chomp_size = chomp_size

    def forward(self, x):
        """
        其实这就是一个裁剪的模块，裁剪多出来的padding
        """
        return x[:, :, :-self.chomp_size].contiguous()


class TemporalBlock(nn.Module):
    def __init__(self, n_inputs, n_outputs, kernel_size, stride, dilation, padding, dropout=0.2):
        """
        相当于一个Residual block

        :param n_inputs: int, 输入通道数
        :param n_outputs: int, 输出通道数
        :param kernel_size: int, 卷积核尺寸
        :param stride: int, 步长，一般为1
        :param dilation: int, 膨胀系数
        :param padding: int, 填充系数
        :param dropout: float, dropout比率
        """
        super(TemporalBlock, self).__init__()
        self.conv1 = weight_norm(nn.Conv1d(n_inputs, n_outputs, kernel_size,
                                           stride=stride, padding=padding, dilation=dilation))
        # 经过conv1，输出的size其实是(Batch, input_channel, seq_len + padding)
        self.chomp1 = Chomp1d(padding)  # 裁剪掉多出来的padding部分，维持输出时间步为seq_len
        self.relu1 = nn.ReLU()
        self.dropout1 = nn.Dropout(dropout)

        self.conv2 = weight_norm(nn.Conv1d(n_outputs, n_outputs, kernel_size,
                                           stride=stride, padding=padding, dilation=dilation))
        self.chomp2 = Chomp1d(padding)  # 裁剪掉多出来的padding部分，维持输出时间步为seq_len
        self.relu2 = nn.ReLU()
        self.dropout2 = nn.Dropout(dropout)
        self.net = nn.Sequential(self.conv1, self.chomp1, self.relu1, self.dropout1,
                                 self.conv2, self.chomp2, self.relu2, self.dropout2,
                                 )
        self.downsample = nn.Conv1d(n_inputs, n_outputs, 1) if n_inputs != n_outputs else None
        self.relu = nn.ReLU()
        self.init_weights()

    def init_weights(self):
        """
        参数初始化

        :return:
        """
        self.conv1.weight.data.normal_(0, 0.01)
        self.conv2.weight.data.normal_(0, 0.01)
        if self.downsample is not None:
            self.downsample.weight.data.normal_(0, 0.01)

    def forward(self, x):
        """
        :param x: size of (Batch, input_channel, seq_len)
        :return:
        """
        out = self.net(x)
        res = x if self.downsample is None else self.downsample(x)
        return self.relu(res + out)


class ECABlock(nn.Module):
    def __init__(self, c, b=1, gamma=2):
        super(ECABlock, self).__init__()
        # 计算自适应卷积核大小
        kernel_size = int(abs(math.log(c, 2) + b) / gamma)
        # 确保卷积核大小为奇数
        if kernel_size % 2 == 0:
            kernel_size += 1
        # 初始化自适应平均池化和一维卷积层
        self.avg_pool = nn.AdaptiveAvgPool1d(1)
        self.conv1 = nn.Conv1d(c, c, kernel_size=kernel_size, padding=(kernel_size - 1) // 2, bias=False)
        self.sig = nn.PReLU()

    def forward(self, x):
        # 全局平均池化
        y = self.avg_pool(x)
        # 一维卷积
        y = self.conv1(y)
        # Sigmoid激活
        y = self.sig(y)
        return y + x


class TIME_Conv(nn.Module):
    def __init__(self, n_inputs, n_outputs, kernel_size, stride, dropout=0.2, num_layers=9):
        super(TIME_Conv, self).__init__()
        self.num_layers = num_layers
        self.time_conv = nn.ModuleList()
        for i in range(num_layers):
            dilation_size = 2 ** i
            self.time_conv.append(ECABlock(n_inputs))
            self.time_conv.append(TemporalBlock(n_inputs, n_outputs, kernel_size, stride,
                                                dilation=dilation_size, padding=(kernel_size - 1) * dilation_size,
                                                dropout=dropout))
        self.one1d = nn.Conv1d(n_inputs * num_layers * 2, n_outputs, kernel_size=1, stride=1)
        self.Prelu = nn.PReLU()
        self.spc = SPCModule1D(n_inputs, n_outputs)
        self.psa = PSAModule1D(n_outputs)

    def forward(self, x):
        x = self.time_conv[0](x)
        y = x
        for conv in self.time_conv[1:]:
            x = conv(x)
            y = torch.cat((y, x), dim=1)
        y = self.one1d(y)
        x = self.spc(x)
        x = self.psa(x)
        return self.Prelu(y + x)


class SPCModule1D(nn.Module):
    def __init__(self, in_channels, out_channels, kernel_sizes=[7, 9]):
        super(SPCModule1D, self).__init__()
        self.groups = []
        self.scales = len(kernel_sizes)

        split_channels = in_channels // self.scales
        for ks in kernel_sizes:
            group_channels = 2 ** ((ks - 1) // 2)
            if split_channels > group_channels:
                while split_channels % group_channels != 0:
                    group_channels = group_channels + 1
            if split_channels < group_channels:
                while split_channels % group_channels != 0:
                    group_channels = group_channels - 1
            padding = ks // 2
            self.groups.append(nn.Conv1d(split_channels, out_channels // self.scales,
                                         kernel_size=ks, padding=padding, groups=group_channels))

        self.groups = nn.ModuleList(self.groups)

    def forward(self, x):
        split_tensors = torch.split(x, x.size(1) // self.scales, dim=1)
        outputs = [group(tensor) for tensor, group in zip(split_tensors, self.groups)]
        return torch.cat(outputs, dim=1)


class SEWeightModule1D(nn.Module):
    def __init__(self, channel):
        super(SEWeightModule1D, self).__init__()
        self.avg_pool = nn.AdaptiveAvgPool1d(1)
        self.fc = nn.Sequential(
            nn.Linear(channel, channel // 2, bias=False),
            nn.ReLU(inplace=True),
            nn.Linear(channel // 2, channel, bias=False),
            nn.Sigmoid()
        )

    def forward(self, x):
        b, c, _ = x.size()
        y = self.avg_pool(x).view(b, c)
        y = self.fc(y).view(b, c, 1)
        return x * y.expand_as(x)


class PSAModule1D(nn.Module):
    def __init__(self, channels):
        super(PSAModule1D, self).__init__()
        self.se_weight_modules = nn.ModuleList([SEWeightModule1D(channels // 4) for _ in range(4)])

    def forward(self, x):
        split_tensors = torch.split(x, x.size(1) // 4, dim=1)
        outputs = [weight_module(tensor) for tensor, weight_module in zip(split_tensors, self.se_weight_modules)]
        outputs = torch.cat(outputs, dim=1)
        return F.softmax(outputs, dim=1)
