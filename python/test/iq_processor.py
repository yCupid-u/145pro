# -*- coding: utf-8 -*-
import numpy as np


def process_iq_segment(segment_iq, segment_len):
    """
    处理单段IQ数据。
    该函数将IQ数据转换为频域特征，以供神经网络使用。
    这是项目中唯一的数据处理函数，确保训练和预测的一致性。
    """
    try:
        # 1. 检查输入数据长度是否正确
        if len(segment_iq) != segment_len * 2:
            return None

        # 2. 将交错的float数据转换为复数数组
        complex_data = segment_iq[0::2] + 1j * segment_iq[1::2]

        # 3. 执行快速傅利叶变换 (FFT)
        fft_result = np.fft.fft(complex_data)

        # 4. 将零频率分量移动到频谱中心，并计算幅度
        fft_magnitude = np.abs(np.fft.fftshift(fft_result))

        # 5. 特征提取/降采样
        feature_vector = fft_magnitude[::1]

        # 6. 归一化
        mean = np.mean(feature_vector)
        std = np.std(feature_vector)
        if std > 0:
            feature_vector = (feature_vector - mean) / std

        # 7. 调整形状以匹配模型输入要求
        return feature_vector.reshape(1, 1, -1).astype(np.float32)

    except Exception as e:
        print(f"处理数据段时出错: {e}")
        return None

