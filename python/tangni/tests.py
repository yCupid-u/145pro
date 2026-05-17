from scipy.fft import fft, fftshift
from MGCNN import MGCNN
import numpy as np
from utis import scale_to_new_range
import glob

import os

fourcable = MGCNN(data_path='./data/FL2K_TIME',
                  model_save_file_name='./training/FL2K_TIME-ll-model/FL2K_TIME-ll.h5',
                  project_name='FL2K_TIME-ll',shape=(1000, 1))


def time2fft(data_I, data_Q):
    data_complex = []
    for i, q in zip(data_I, data_Q):
        data_complex.append(complex(i, q))
    data_fft = fftshift(fft(np.array(data_complex)))
    mag = 20 * np.log(abs(data_fft)/max(abs(data_fft)))
    return np.round(mag, 2)

def cable_detect(data_path):
    data = np.fromfile(data_path, 'float32')
    cut_len = 50000
    data_I = data[::2]
    data_Q = data[1::2]
    fft_list = []
    sample_num = len(data) // (cut_len * 2)
    # 对数据进行傅里叶转化
    value = []
    for i in range(sample_num):
        fft_data = time2fft(data_I[i * cut_len: (i + 1) * cut_len],
                            data_Q[i * cut_len: (i + 1) * cut_len])
        peak_index = len(fft_data) // 2
        peak_data = fft_data[peak_index - 500:peak_index + 500]
        peak_data = scale_to_new_range(peak_data, 0, 1)
        # peak_fft_list.append(peak_data)
        peak_data = peak_data.reshape(1, 1000, 1)
        v = fourcable.predict(peak_data)
        value.append(v[0])
    # 使用np.unique获取唯一值及其出现次数
    value = np.array(value)
    values, counts = np.unique(value, return_counts=True)
    # 找到最大出现次数
    max_count = np.max(counts)
    # 找到所有出现次数等于最大出现次数的值
    modes = values[counts == max_count]
    # 检查众数的数量
    if len(modes) > 1:
        result = -1
    else:
        result = modes[0]
    return result


if __name__ == '__main__':
    file_path = r'D:\WorkSpace\145\projectPY\共享\中\iq_data60hz_1756821567940_WithNoise_20250902_215938\slice_0000.iq'

    result = cable_detect(file_path)
    print(result)
