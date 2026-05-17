import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
from scipy.fftpack import fft, fftshift


# ---------------------------------------------------------------------------
# 1. 模型定义 (Model Definition)
# ---------------------------------------------------------------------------
class Bottlrneck(torch.nn.Module):
    """A standard residual bottleneck block."""
    def __init__(self, In_channel, Med_channel, Out_channel, downsample=False):
        super(Bottlrneck, self).__init__()
        self.stride = 2 if downsample else 1
        self.layer = torch.nn.Sequential(
            torch.nn.Conv1d(In_channel, Med_channel, 3, self.stride, 1),
            torch.nn.BatchNorm1d(Med_channel),
            torch.nn.ReLU(),
            torch.nn.Conv1d(Med_channel, Out_channel, 3, 1, 1),
            torch.nn.BatchNorm1d(Out_channel),
            torch.nn.ReLU(),
        )
        # A 1x1 conv is needed to match dimensions if channels change or downsampling occurs.
        self.res_layer = torch.nn.Conv1d(In_channel, Out_channel, 1,
                                         self.stride) if In_channel != Out_channel or downsample else None

    def forward(self, x):
        residual = self.res_layer(x) if self.res_layer is not None else x
        return self.layer(x) + residual


class IBNBottleneck1D(nn.Module):
    """A residual bottleneck block with Instance-Batch Normalization."""
    expansion = 1

    def __init__(self, in_channels, out_channels, stride=1, downsample=None, IN=True):
        super(IBNBottleneck1D, self).__init__()
        self.conv1 = nn.Conv1d(in_channels, out_channels, kernel_size=1, bias=False)
        self.bn1 = nn.BatchNorm1d(out_channels)
        self.conv2 = nn.Conv1d(out_channels, out_channels, kernel_size=3, stride=stride, padding=1, bias=False)
        self.bn2 = nn.BatchNorm1d(out_channels)
        self.conv3 = nn.Conv1d(out_channels, out_channels * self.expansion, kernel_size=1, bias=False)
        self.bn3 = nn.BatchNorm1d(out_channels * self.expansion)
        self.IN = nn.InstanceNorm1d(out_channels * self.expansion, affine=True) if IN else None
        self.relu = nn.ReLU(inplace=True)
        self.downsample = downsample

    def forward(self, x):
        residual = x
        out = self.relu(self.bn1(self.conv1(x)))
        out = self.relu(self.bn2(self.conv2(out)))
        out = self.bn3(self.conv3(out))
        if self.downsample is not None:
            residual = self.downsample(x)
        out += residual
        if self.IN is not None:
            out = self.IN(out)
        return self.relu(out)


class Model(torch.nn.Module):
    """The main model architecture with added Dropout for regularization."""
    def __init__(self, in_channels=1, num_class=4, dropout_rate=0.5):
        super(Model, self).__init__()
        self.c = 8
        # Feature extraction part
        self.features = torch.nn.Sequential(
            torch.nn.Conv1d(in_channels, self.c, kernel_size=7, stride=2, padding=3),
            IBNBottleneck1D(self.c, self.c),
            torch.nn.MaxPool1d(3, 2, 1),
            torch.nn.Dropout1d(0.1),
            Bottlrneck(self.c, self.c, self.c, False),
            IBNBottleneck1D(self.c, self.c),
            Bottlrneck(self.c, self.c, self.c, False),
            torch.nn.Dropout1d(0.1),
            Bottlrneck(self.c, self.c * 2, self.c * 2, True),
            IBNBottleneck1D(self.c * 2, self.c * 2),
            Bottlrneck(self.c * 2, self.c * 2, self.c * 2, False),
            torch.nn.Dropout1d(0.2),
            Bottlrneck(self.c * 2, self.c * 4, self.c * 4, True),
            Bottlrneck(self.c * 4, self.c * 4, self.c * 4, False),
            torch.nn.Dropout1d(0.2),
            Bottlrneck(self.c * 4, self.c * 8, self.c * 8, True),
            Bottlrneck(self.c * 8, self.c * 8, self.c * 8, False),
            torch.nn.AdaptiveAvgPool1d(1)
        )
        # Classifier part
        self.classifier = torch.nn.Sequential(
            torch.nn.Dropout(dropout_rate),
            torch.nn.Linear(self.c * 8, self.c * 4),
            torch.nn.ReLU(),
            torch.nn.Dropout(dropout_rate * 0.5),
            torch.nn.Linear(self.c * 4, num_class)
        )

    def forward(self, x):
        """Defines the forward pass of the data through the network."""
        x = self.features(x)
        x = x.view(-1, self.c * 8)  # Flatten the feature map
        x = self.classifier(x)
        return x

# ---------------------------------------------------------------------------
# 2. 数据预处理函数 (Data Preprocessing Functions)
# ---------------------------------------------------------------------------
def normalized(origin_signal):
    """Removes DC component and normalizes the signal."""
    y = origin_signal - np.mean(origin_signal)
    max_abs = np.max(np.abs(y))
    return y / max_abs if max_abs != 0 else y


def time2fft(data_I, data_Q):
    """Converts I/Q data to spectrum data."""
    data_complex = data_I + 1j * data_Q
    data_fft = fftshift(fft(data_complex))
    abs_fft = np.abs(data_fft)
    max_val = np.max(abs_fft) if np.max(abs_fft) > 0 else 1
    mag = 20 * np.log10(abs_fft / max_val) - 60
    return np.round(mag, 2)


# ---------------------------------------------------------------------------
# 3. 核心预测函数 (Core Prediction Function)
# ---------------------------------------------------------------------------
# CABLE_TYPE_MAPPING = {
#     0: "串行通信线",
#     1: "VGA线",
#     2: "网线",
#     3: "被复线",
#     # 4: "其他" # Assuming the model is 4-class based on `num_class=4`
# }

CABLE_TYPE_MAPPING = {
    0: "串行通信线",
    1: "网线",
    2: "被复线",
    3: "VGA线",
    # 4: "其他" # Assuming the model is 4-class based on `num_class=4`
}

def predict_single_cable_type(file_path: str, model: nn.Module):
    """
    Core function for first-layer classification.
    Receives a file path and a model, returns the prediction.
    Its preprocessing logic is now fully aligned with the training script.
    """
    try:
        # 1. Read the same amount of data as used in training for one segment.
        # The training script uses 80,000 I/Q points as a segment.
        cut_len = 80000

        data = np.fromfile(file_path, dtype='float32')

        # Ensure the file is long enough to process at least one segment
        if len(data) < cut_len * 2:
            raise ValueError(f"File needs at least {cut_len * 2} points, but only has {len(data)}.")

        # Take the first segment from the beginning of the file
        data_I = data[0: cut_len * 2: 2]
        data_Q = data[1: cut_len * 2: 2]

        # 2. Apply the exact same preprocessing pipeline
        # a. Normalize the 80,000 points
        data_I_normalized = normalized(data_I)
        data_Q_normalized = normalized(data_Q)

        # b. Perform FFT on the 80,000 points to get an 80,000-point spectrum
        fft_data_full = time2fft(data_I_normalized, data_Q_normalized)

        # 3. Generate the model sample in the exact same way
        # The training script splits the 80k spectrum into 8 samples of 10k.
        # For prediction, we can use the first slice as a representative sample.
        final_sample_data = fft_data_full[:10000]

        # Reshape to (batch_size, channels, length) to fit the model input
        input_tensor = torch.from_numpy(final_sample_data).reshape(1, 1, -1).to(dtype=torch.float32)

        # 4. Use the model for prediction
        model.eval()  # Set the model to evaluation mode
        with torch.no_grad():
            prediction = model(input_tensor)
            probabilities = F.softmax(prediction, dim=1)

            confidence = probabilities.max().item()
            predicted_class_index = probabilities.argmax(dim=1).item()
            predicted_label = CABLE_TYPE_MAPPING.get(predicted_class_index, "其他类")

            result = {
                "cable_type": predicted_label,
                "confidence": confidence
            }

        return result

    except Exception as e:
        print(f"Error processing file {file_path}: {e}")
        return {"cable_type": "分析失败", "confidence": 0.0}