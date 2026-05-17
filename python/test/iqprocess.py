# -*- coding: utf-8 -*-
import numpy as np
from scipy.fftpack import fft, fftshift


# --- 1. 基础处理函数 ---

def normalized(origin_signal):
    """
    消除直流分量并归一化。
    """
    y = origin_signal.astype(np.float32)
    y = y - np.mean(y)
    max_abs_y = np.max(np.abs(y))
    if max_abs_y > 0:
        y = y / max_abs_y
    return y


def time2fft(data_I, data_Q):
    """
    将IQ数据转为频谱数据。
    """
    data_complex = data_I + 1j * data_Q
    data_fft = fftshift(fft(data_complex))
    abs_fft = np.abs(data_fft)
    max_val = np.max(abs_fft) if np.max(abs_fft) > 0 else 1

    # --- [修改点] 增加数值稳定性 ---
    # 防止 log10(0) 导致 -inf。我们添加一个很小的数 (epsilon)。
    # 1e-12 相当于 -120 dB，是一个安全的下限。
    log_input = (abs_fft / max_val) + 1e-12
    mag = 20 * np.log10(log_input) - 60

    return np.round(mag, 2)


# --- 2. 封装好的高级处理函数 ---

def process_iq_segment(iq_data, segment_len=80000, sub_segment_len=10000):
    """
    将一段原始IQ数据，完整处理成可以输入模型的Numpy数组。
    这是所有数据处理的统一入口。
    """
    if len(iq_data) < segment_len * 2:
        return None
    iq_data_segment = iq_data[:segment_len * 2]
    data_I = iq_data_segment[::2]
    data_Q = iq_data_segment[1::2]
    data_I = normalized(data_I)
    data_Q = normalized(data_Q)
    fft_mag = time2fft(data_I, data_Q)
    num_sub_segments = segment_len // sub_segment_len
    model_ready_data = fft_mag.reshape(num_sub_segments, 1, sub_segment_len)
    return model_ready_data
