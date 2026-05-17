import numpy as np
import pandas as pd
import torch
from matplotlib import pyplot as plt
from io import BytesIO
import torch.nn.functional as F
from skimage.transform import resize



MODEL_PUBLIC_DIR = "model"
SVG_OUTPUT_PATH = 'output/output.svg'

plt.rcParams['font.sans-serif'] = ['SimHei']  # 显示中文
plt.rcParams['axes.unicode_minus'] = False  # 正常显示负号

CAM_PUBLIC_PATH = "\cam"
SERIAL_MODEL_PATH = MODEL_PUBLIC_DIR + CAM_PUBLIC_PATH + "/SerialModel/model_epoch34.pth"
# SERIAL_MODEL_PATH = MODEL_PUBLIC_DIR + "/cam/SerialModel/model.pt"
NET_MODEL_PATH = MODEL_PUBLIC_DIR + CAM_PUBLIC_PATH + "/NetModel/model_epoch49.pth"
BFX_MODEL_PATH = MODEL_PUBLIC_DIR + CAM_PUBLIC_PATH + "/BfxModel/model_epoch47.pth"
VGA_MODEL_PATH = MODEL_PUBLIC_DIR + CAM_PUBLIC_PATH + "/VGAModel/model_epoch25.pth"


def split(data, sample_length=10000):
    data = data.T
    result_data = []
    splitted_files_num = len(data) // sample_length
    for i in range(splitted_files_num):
        sample = data[0 + i * sample_length:(i + 1) * sample_length]
        result_data.append(sample)
    data = np.array(result_data)
    return np.array(data)


class GradCAM:
    def __init__(self, model, target_layer):
        self.model = model
        self.target_layer = target_layer
        self.gradients = None
        self.activations = None
        self.hook_layers()

    def hook_layers(self):
        def forward_hook(module, input, output):
            self.activations = output.detach()

        def backward_hook(module, grad_in, grad_out):
            self.gradients = grad_out[0].detach()

        target_layer = dict(self.model.named_modules())[self.target_layer]
        target_layer.register_forward_hook(forward_hook)
        target_layer.register_full_backward_hook(backward_hook)

    def generate_cam(self, input_tensor, target_tensor):
        self.model.zero_grad()
        output = self.model(input_tensor)

        # Define the loss as the MSE between the model output and the target
        loss = F.mse_loss(output, target_tensor)
        loss.backward()

        gradients = self.gradients
        activations = self.activations

        # Compute the weights
        weights = torch.mean(gradients, dim=(2), keepdim=True)
        cam = torch.sum(weights * activations, dim=1, keepdim=True)

        # Apply ReLU to the CAM
        cam = F.relu(cam)
        cam = cam - cam.min()
        cam = cam / cam.max()
        cam = cam.cpu().numpy()
        cam = resize(cam[0, 0], (input_tensor.shape[2],))

        return cam

    def plot_grad_cam(self, input_signal, cam, ax1, ax2):
        """绘制输入信号和Grad-CAM的子图"""
        ax1.plot(input_signal, label="输入信号")
        ax1.set_title("输入信号")
        ax1.legend()

        ax2.plot(cam, label="热力曲线", color='r')
        ax2.set_title("热力曲线")
        ax2.legend()


def normalize(data):
    y = data - np.mean(data)
    y = y / np.max(np.abs(y))
    return y


def doSerialModel(path):
    # 读取CSV并转换为NPY
    # model = torch.load(r'D:\pythonProject1\Knowledge Graph\saved_model\cam\SerialModel\model.pth', map_location='cpu')
    # model = torch.load(SERIAL_MODEL_PATH, map_location='cpu')
    model = torch.load(SERIAL_MODEL_PATH, map_location='cpu', weights_only=False)
    data = pd.read_csv(path, usecols=[0, 1])
    data_col0 = np.array(data.iloc[:, 0])  # 带噪信号
    data_col1 = np.array(data.iloc[:, 1])  # 原始信号

    data_col0 = data_col0[:int(len(data) * 0.3)]  # 取前30%的数据
    data_col1 = data_col1[:int(len(data) * 0.3)]  # 取前30%的数据

    # 归一化处理
    noisy_data = normalize(data_col0)
    original_data = normalize(data_col1)

    # 切分处理
    split_ndata = split(noisy_data)
    split_rdata = split(original_data)

    t_noisy_data = split_ndata[1015]
    t_original_data = split_rdata[1015]

    # 转换为PyTorch张量
    noisy_tensor = torch.tensor(t_noisy_data).reshape(1, 1, -1).float().to('cpu')
    original_tensor = torch.tensor(t_original_data).reshape(1, 1, -1).float().to('cpu')


    model.eval()

    grad_cam = GradCAM(model, target_layer='model.9.psa')

    # 生成Grad-CAM
    cam = grad_cam.generate_cam(noisy_tensor, original_tensor)

    # 创建图像，显示输入信号和Grad-CAM
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 8))
    grad_cam.plot_grad_cam(t_noisy_data, cam, ax1, ax2)

    # # 保存为SVG
    # img_buf = BytesIO()
    # plt.savefig(img_buf, format='svg')
    # plt.close(fig)
    # img_buf.seek(0)

    return {
        "input_signal": t_noisy_data,
        "original_signal": t_original_data,
        "cam_curve": cam
    }


def doNetModel(path):
    # 读取CSV并转换为NPY
    data = pd.read_csv(path, usecols=[0, 1])
    data_col0 = np.array(data.iloc[:, 0])  # 带噪信号
    data_col1 = np.array(data.iloc[:, 1])  # 原始信号

    data_col0 = data_col0[:int(len(data) * 0.3)]  # 取前30%的数据
    data_col1 = data_col1[:int(len(data) * 0.3)]  # 取前30%的数据

    # 归一化处理
    noisy_data = normalize(data_col0)
    original_data = normalize(data_col1)

    # 切分处理
    split_ndata = split(noisy_data)
    split_rdata = split(original_data)

    t_noisy_data = split_ndata[10]  # "E:\net_25Mseg\csv\icmp0.csv"
    t_original_data = split_rdata[10]

    # 转换为PyTorch张量
    noisy_tensor = torch.tensor(t_noisy_data).reshape(1, 1, -1).float().to('cpu')
    original_tensor = torch.tensor(t_original_data).reshape(1, 1, -1).float().to('cpu')

    # 加载模型和Grad-CAM
    # model = torch.load(NET_MODEL_PATH, map_location='cpu')
    model = torch.load(NET_MODEL_PATH, map_location='cpu', weights_only=False)
    model.eval()

    grad_cam = GradCAM(model, target_layer='model.9.psa')

    # 生成Grad-CAM
    cam = grad_cam.generate_cam(noisy_tensor, original_tensor)

    # 创建图像，显示输入信号和Grad-CAM
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 8))
    grad_cam.plot_grad_cam(t_noisy_data, cam, ax1, ax2)

    return {
        "input_signal": t_noisy_data,
        "original_signal": t_original_data,
        "cam_curve": cam
    }


def doBfxModel(path):
    # 读取CSV并转换为NPY
    data = pd.read_csv(path, usecols=[0, 1])
    data_col0 = np.array(data.iloc[:, 0])  # 带噪信号
    data_col1 = np.array(data.iloc[:, 1])  # 原始信号

    data_col0 = data_col0[:int(len(data) * 0.3)]  # 取前30%的数据
    data_col1 = data_col1[:int(len(data) * 0.3)]  # 取前30%的数据

    # 归一化处理
    noisy_data = normalize(data_col0)
    original_data = normalize(data_col1)

    # 切分处理
    split_ndata = split(noisy_data)
    split_rdata = split(original_data)

    t_noisy_data = split_ndata[10]
    t_original_data = split_rdata[10]

    # 转换为PyTorch张量
    noisy_tensor = torch.tensor(t_noisy_data).reshape(1, 1, -1).float().to('cpu')
    original_tensor = torch.tensor(t_original_data).reshape(1, 1, -1).float().to('cpu')

    # 加载模型和Grad-CAM
    # model = torch.load(BFX_MODEL_PATH, map_location='cpu')
    model = torch.load(BFX_MODEL_PATH, map_location='cpu', weights_only=False)
    model.eval()

    grad_cam = GradCAM(model, target_layer='model.9.psa')

    # 生成Grad-CAM
    cam = grad_cam.generate_cam(noisy_tensor, original_tensor)

    # 创建图像，显示输入信号和Grad-CAM
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 8))
    grad_cam.plot_grad_cam(t_noisy_data, cam, ax1, ax2)

    return {
        "input_signal": t_noisy_data,
        "original_signal": t_original_data,
        "cam_curve": cam
    }


def doVGAModel(path):
    # 读取CSV并转换为NPY
    data = pd.read_csv(path, usecols=[0, 1])
    data_col0 = np.array(data.iloc[:, 0])  # 带噪信号
    data_col1 = np.array(data.iloc[:, 1])  # 原始信号

    data_col0 = data_col0[:int(len(data) * 0.3)]  # 取前30%的数据
    data_col1 = data_col1[:int(len(data) * 0.3)]  # 取前30%的数据

    # 归一化处理
    noisy_data = normalize(data_col0)
    original_data = normalize(data_col1)

    # 切分处理
    split_ndata = split(noisy_data)
    split_rdata = split(original_data)

    t_noisy_data = split_ndata[1]  # air0_0
    t_original_data = split_rdata[1]

    # 转换为PyTorch张量
    noisy_tensor = torch.tensor(t_noisy_data).reshape(1, 1, -1).float().to('cpu')
    original_tensor = torch.tensor(t_original_data).reshape(1, 1, -1).float().to('cpu')

    # 加载模型和Grad-CAM
    # model = torch.load(VGA_MODEL_PATH, map_location='cpu')
    model = torch.load(VGA_MODEL_PATH, map_location='cpu', weights_only=False)
    model.eval()

    grad_cam = GradCAM(model, target_layer='model.9.psa')

    # 生成Grad-CAM
    cam = grad_cam.generate_cam(noisy_tensor, original_tensor)

    # 创建图像，显示输入信号和Grad-CAM
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 8))
    grad_cam.plot_grad_cam(t_noisy_data, cam, ax1, ax2)

    return {
        "input_signal": t_noisy_data,
        "original_signal": t_original_data,
        "cam_curve": cam
    }
