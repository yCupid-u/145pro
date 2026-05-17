import argparse
import glob
import os
import random
import base64
from collections import Counter
from datetime import datetime
from io import BytesIO

import numpy as np
from matplotlib import pyplot as plt
from torch import nn
import torch.nn.functional as F
import torch

# Ensure Chinese characters can be displayed correctly
plt.rcParams['font.sans-serif'] = ['SimHei']
plt.rcParams['axes.unicode_minus'] = False


# --- Model Definitions (SELayer, SM, BM, Model) remain the same ---
# SELayer class
class SELayer(nn.Module):
    def __init__(self, channel, reduction=2):
        super(SELayer, self).__init__()
        self.avg_pool = nn.AdaptiveAvgPool1d(1)
        self.fc = nn.Sequential(
            nn.Linear(channel, channel // reduction, bias=False),
            nn.ReLU(inplace=True),
            nn.Linear(channel // reduction, channel, bias=False),
            nn.Sigmoid()
        )

    def forward(self, x):
        b, c, _ = x.size()
        y = self.avg_pool(x).view(b, c)
        y = self.fc(y).view(b, c, 1)
        return x * y.expand_as(x)


class SM(nn.Module):
    def __init__(self):
        super(SM, self).__init__()
        self.conv1 = nn.Conv1d(in_channels=1, out_channels=8, kernel_size=3, stride=1)
        self.pool1 = nn.MaxPool1d(kernel_size=3, stride=2, padding=1)
        self.se1 = SELayer(8)
        self.conv2 = nn.Conv1d(in_channels=8, out_channels=16, kernel_size=5, stride=1)
        self.pool2 = nn.MaxPool1d(kernel_size=3, stride=2, padding=1)
        self.conv3 = nn.Conv1d(in_channels=16, out_channels=32, kernel_size=7, stride=1)
        self.pool3 = nn.MaxPool1d(kernel_size=3, stride=2, padding=1)
        self.conv4 = nn.Conv1d(in_channels=32, out_channels=64, kernel_size=9, stride=1)
        self.pool4 = nn.MaxPool1d(kernel_size=3, stride=2, padding=1)
        self.se4 = SELayer(64)
        self.flatten = nn.Flatten()
        self.fc1 = nn.Linear(39616, 128)
        self.dropout = nn.Dropout(0.1)
        self.fc2 = nn.Linear(128, 5)

    def forward(self, x):
        b, c, l = x.shape
        x = x.reshape(b, 1, l)
        x = F.relu(self.conv1(x))
        x = self.pool1(x)
        x = self.se1(x)
        x = F.relu(self.conv2(x))
        x = self.pool2(x)
        x = F.relu(self.conv3(x))
        x = self.pool3(x)
        x = F.relu(self.conv4(x))
        x = self.pool4(x)
        x = self.se4(x)
        x = self.flatten(x)
        x = F.relu(self.fc1(x))
        x = self.dropout(x)
        x = self.fc2(x)
        return x


# --- Helper Functions (process_segments, normalized, time2fft, time_plot) remain the same ---

def process_segments(segments, factor, down_length):
    """Processes each data segment, downsamples it, and returns the combined data."""
    num_samples = len(segments)
    downsampled_segments = np.zeros((factor, down_length))

    for i in range(down_length):
        for j in range(factor):
            if i * factor + j < num_samples:
                downsampled_segments[j, i] = segments[i * factor + j]

    batch_data = np.concatenate(downsampled_segments, axis=0)
    return batch_data


def normalized(origin_signal):
    """Normalizes the signal using Z-score standardization."""
    if len(origin_signal) > 0:
        mean = np.mean(origin_signal)
        std = np.std(origin_signal)
        if std < 1e-6:
            std = 1e-6
        return (origin_signal - mean) / std
    return origin_signal


def time2fft(data_I, data_Q):
    """Converts IQ data to frequency spectrum data (NumPy implementation)."""
    data_complex = data_I + 1j * data_Q
    data_fft = np.fft.fftshift(np.fft.fft(data_complex))
    mag = 20 * np.log10(np.abs(data_fft) / (np.max(np.abs(data_fft)) + 1e-12) + 1e-12) - 60
    return np.round(mag, 2)


def time_plot(data, fs, fig_name, ax, show_time=True, title_position='top', is_mapped=False):
    """Plots time-domain graphs with support for result mapping."""
    data_len = len(data)
    data_time = data_len / fs * 1000  # Convert to ms
    x_list = np.linspace(0, data_time, data_len)

    if is_mapped:
        ax.plot(x_list, data)
        mapping = {
            0: 9600, 1: 14400, 2: 19200, 3: 38400,
            4: 56000, 5: 57600, 6: 115200, -1: "其他类"
        }
        ax.set_yticks(list(mapping.keys()))
        ax.set_yticklabels([mapping[i] for i in mapping.keys()])
        ax.set_ylabel('波特率', fontsize=12)
    else:
        ax.plot(x_list, data)

    ax.grid(True)
    ax.set_title(fig_name, fontsize=14, pad=20, loc='center', y=1.0 if title_position == 'top' else -0.2)

    if show_time:
        ax.set_xlabel('时间(ms)', fontsize=12)
    else:
        ax.set_xticklabels([])

    data_min, data_max = np.min(data), np.max(data)
    edge = (data_max - data_min) * 0.2
    ax.set_ylim([data_min - edge, data_max + edge])
    ax.set_xlim([0, data_time])
    plt.subplots_adjust(left=0.1, right=0.9, top=0.9, bottom=0.1)


# --- Core Processing Functions ---

def doSerialModel_single_file(path, model, max_slices=1000):
    """Processes a single IQ file and returns the signal and final classification result."""
    try:
        sample_length = 80000
        down_length = 10000
        factor = int(sample_length / down_length)
        classifications = []

        data = np.fromfile(path, dtype='float32')
        data_I = normalized(data[::2])
        data_Q = normalized(data[1::2])

        num_segments = len(data_I) // sample_length
        if num_segments == 0:
            print(f"File {path} has insufficient data, skipping.")
            return None, None

        selected_segments = random.sample(range(num_segments), min(max_slices, num_segments))

        for i in selected_segments:
            fft_data = time2fft(
                data_I[i * sample_length: (i + 1) * sample_length],
                data_Q[i * sample_length: (i + 1) * sample_length]
            )
            # fft_data = normalized(fft_data)  # Standardize the spectrum

            # 新增：对频谱做标准化（与训练数据一致）
            fft_mean = np.mean(fft_data)
            fft_std = np.std(fft_data)
            if fft_std < 1e-6:
                fft_std = 1e-6
            fft_data = (fft_data - fft_mean) / fft_std  # 关键：与训练数据的频谱标准化对齐

            processed_data = process_segments(fft_data, factor, down_length).reshape(-1, 1, 10000)
            for fd in processed_data:
                with torch.no_grad():
                    fd_tensor = torch.from_numpy(fd.reshape(1, 1, -1)).float()
                    prediction = model(fd_tensor)
                    probabilities = F.softmax(prediction, dim=1)
                    if probabilities.max() >= 0.9:
                        classifications.append(probabilities.argmax(dim=1).item())
                    else:
                        classifications.append(-1)

        final_class = Counter(classifications).most_common(1)[0][0] if classifications else -1
        return data_I, final_class
    except Exception as e:
        print(f"Error processing file {path}: {e}")
        return None, None


def generate_unique_filename(output_dir, base_name="output", extension=".svg"):
    """Generates a unique filename using a timestamp."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return os.path.join(output_dir, f"{base_name}_{timestamp}{extension}")


# --- MODIFIED: This is the key function updated for your API ---
def process_all_iq_files(iq_file_paths, model, svg_output_path, max_slices=1000):
    """
    Processes a list of IQ files, combines their signals, and generates a single SVG plot.

    Args:
        iq_file_paths (list): A list of strings with paths to the IQ files.
        model: The loaded PyTorch model for inference.
        svg_output_path (str): The directory to save the output SVG file.
        max_slices (int): The maximum number of slices to process per file.

    Returns:
        str: The file path of the generated SVG, or None if processing fails.
    """
    if not os.path.exists(svg_output_path):
        os.makedirs(svg_output_path)

    print(f"Starting to process {len(iq_file_paths)} IQ files.")

    if not iq_file_paths:
        print("No IQ file paths were provided.")
        return None

    all_signals = []
    all_results = []

    for iq_file in iq_file_paths:
        print(f"Processing file: {iq_file}")
        signal, final_class = doSerialModel_single_file(iq_file, model, max_slices)
        if signal is not None:
            all_signals.append(signal)
            all_results.append(np.full_like(signal, final_class))

    if not all_signals:
        print("Failed to process any files, no result image will be generated.")
        return None

    all_signals_concat = np.concatenate(all_signals)
    all_results_concat = np.concatenate(all_results)

    print("Concatenating all signals and plotting the image...")
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 6))

    time_plot(all_signals_concat, 3125000, '串行原始信号', ax1, True, 'top')
    time_plot(all_results_concat, 3125000, '标记结果', ax2, False, 'bottom', is_mapped=True)

    combined_svg_filename = generate_unique_filename(svg_output_path, "combined_serial_result")

    # Save figure to an in-memory buffer
    img_buf = BytesIO()
    plt.savefig(img_buf, format='svg', bbox_inches='tight')
    plt.close(fig)  # Close the plot to free memory, crucial for server applications
    img_buf.seek(0)

    with open(combined_svg_filename, 'wb') as f:
        f.write(img_buf.read())
    print(f"Combined SVG saved to {combined_svg_filename}")

    print("Processing complete!")
    return combined_svg_filename


# --- Example Usage (for testing the script directly) ---
if __name__ == "__main__":
    # 1. Load your model
    SNET = SM()
    # Use a placeholder path for the model file
    model_path = r'path/to/your/com_model.pt'
    if os.path.exists(model_path):
        SNET.load_state_dict(torch.load(model_path, map_location="cpu"))
        SNET.eval()
        print("Model loaded successfully.")
    else:
        print(f"Warning: Model file not found at {model_path}. Using an untrained model.")

    # 2. Define input and output paths
    # Replace with the folder containing your test .iq files
    test_iq_folder = r"path/to/your/iq_files"
    output_directory = "./temp_output"

    # 3. Simulate the API call by creating a list of files
    if os.path.isdir(test_iq_folder):
        # Get a list of all .iq files in the directory
        test_file_list = glob.glob(os.path.join(test_iq_folder, '*.iq'))

        if test_file_list:
            # 4. Call the updated function with the list of files
            print(f"\nFound {len(test_file_list)} files to process.")
            svg_result_path = process_all_iq_files(
                iq_file_paths=test_file_list,
                model=SNET,
                svg_output_path=output_directory
            )
            if svg_result_path:
                print(f"\nTest finished. Output saved to: {svg_result_path}")
            else:
                print("\nTest finished, but no SVG was generated.")
        else:
            print(f"No .iq files found in {test_iq_folder}")
    else:
        print(f"Error: The test directory does not exist: {test_iq_folder}")
