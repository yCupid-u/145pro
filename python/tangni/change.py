import os
import math
import time
import pywt
import math
import numpy as np
# import cvxpy as cvx  # 解决凸优化问题
import scipy.signal as sig
import scipy.fftpack as spfft
from utis import get_logger,mkdir_recursively



def reduce_sample(file_content, original_rate, resampled_rate, sample_len):
    file_content_len = math.floor(original_rate/resampled_rate*sample_len)
    file_content = file_content[:file_content_len]
    new_file_content = []
    gap = math.floor(file_content_len / sample_len)
    for i in range(0, gap):
        sample_column_index = np.arange(i, file_content_len, gap)
        new_data = np.array(file_content)[sample_column_index[:sample_len]]
        new_file_content.append(new_data)
    return new_file_content


def map(data, MIN, MAX):
    d_min = np.min(data)
    d_max = np.max(data)
    return MIN + (MAX - MIN) / (d_max - d_min) * (data - d_min)


def toUint8(x):
    x = int(x)
    if x <= 0:
        x = 0
    elif x >= 255:
        x = 255
    return x


def is_number(s):
    try:
        float(s)
        return True
    except ValueError:
        pass

    try:
        import unicodedata
        unicodedata.numeric(s)
        return True
    except (TypeError, ValueError):
        pass

    return False


def get_sample_from_lvm(lvm_data, length=16384, start_index=40):
    arr = lvm_data.split('\n')
    result = []
    for line in arr[start_index:start_index + length]:
        result.append(float(line.split()[0]))
    # result = map(result, 0, 1)
    return np.array([result])


def get_sample_from_lvm_v2(lvm_data, length=16384):
    arr = lvm_data.split('\n')
    result = []
    if "Comment" in lvm_data:
        # 数据序列中包含表头
        for i in range(len(arr)):
            if "Comment" in arr[i]:
                index = i + 1
                break
        for line in arr[index: index + length]:
            result.append(float(line.split()[0]))
    else:
        # 数据序列中不包含表头
        for line in arr[0:length]:
            result.append(float(line.split()[0]))
    # result = map(result, 0, 1)
    return np.array([result])


def save_sample_to_lvm(output_path, data, file_name, sample_len):
    file_num = len(data)
    file_name = os.path.splitext(file_name)[0]
    for count in range(file_num):
        output_file_path = os.path.join(output_path, "{}_{}.lvm".format(file_name, str(count)))
        f = open(output_file_path, 'w+')
        part_data = data[count]
        for i in range(sample_len):
            f.write(str(part_data[i]))
            if i != (sample_len - 1):
                f.write('\n')
        f.close()

def save_2d_sample_to_lvm(output_path, data, file_name):
    file_num = len(data)
    file_name = os.path.splitext(file_name)[0]
    for count in range(file_num):
        output_file_path = os.path.join(output_path, "{}_{}.lvm".format(file_name, str(count)))
        np.savetxt(output_file_path, data[count])
        # f = open(output_file_path, 'w+')
        # part_data = data[count]
        # for i in range(sample_len):
        #     f.write(str(part_data[i]))
        #     if i != (sample_len - 1):
        #         f.write('\n')
        # f.close()


def calculate_sample_len(sampling_rate, refresh_rate):
    return sampling_rate / refresh_rate


def lvm_to_npy(file_name, input_path, time_output_path=None, fft_output_path=None, cepstrum_output_path=None,
               wavelet_cA_output_path=None,
               wavelet_cD_output_path=None, wavelet_cA_cepstrum_output_path=None, wavelet_cD_cepstrum_output_path=None,
               wavelet_filter_output_path=None, compressive_sensing_output_path=None,
               stft_output_path=None,
               n=5, start_index=0, sample_len=16384, is_one_sample=False, is_lvm=True, is_normalization=False,
               is_resample=True):
    input_file_path = os.path.join(input_path, file_name)
    if os.path.isfile(input_file_path):
        logger.info('[Jump] Start processing ' + file_name)
        # 打开文件
        file = open(input_file_path, 'r')
        # 跳过lvm前面我们不需要的内容，30行
        # 检索到comment标志
        # for _ in range(30):
        #     file.readline()
        # for _ in range(sample_len):
        #     line = file.readline()
        #     if line.isspace():
        #         continue
        #     d = line.split()[0]
        #     if is_number(d):
        #         break
        #     if "Comment" in line:
        #         break
        # 定义一个file_content数组
        file_content = []
        one_sample = []
        i = 0
        # 是否跳过了表头
        is_start_load = False
        # 遍历文件每行内容
        for line in file.readlines():
            if is_start_load is False:
            # 以空格为分割符分割，取第二个分片，强制转换为float型，添加到file_content数组中
                if line.isspace():
                    line = file.readline()
                    continue
                if "Comment" in line:
                    continue
                d = line.split()[0]
                if is_number(d) is False:
                    continue
                else:
                    is_start_load = True
            point_data = float(line.split()[0])
            if is_one_sample and start_index <= i < start_index + sample_len:
                one_sample.append(point_data)
            if is_one_sample and i >= start_index + sample_len:
                return np.array(one_sample)
            file_content.append(point_data)
            i += 1
        # 文件长度
        file_length = len(file_content)
        # 划分数量为文件长度除于划分长度，//的含义是取商的整数部分
        # 1250=20000000//16000
        splitted_files_num = (file_length - start_index) // sample_len
        # 定义一个结果数组list
        result_data = []
        if is_resample:
            result_data = reduce_sample(file_content, 150e6, 1e6, sample_len)
            sample_len = len(result_data[0])
            logger.info(len(result_data))
        else:
            # 1250
            logger.info(splitted_files_num)
            for i in range(splitted_files_num):
                sample = file_content[start_index + i * sample_len:(i + 1) * sample_len]
                # 对数据进行归一化处理
                if is_normalization:
                    sample = map(sample, -1, 1)
                result_data.append(sample)
        data = np.array(result_data)
        # 是否将文件保存成lvm的格式
        # now_date = time.strftime("%Y-%m-%d\n", time.localtime())
        # now_time = time.strftime("%H:%M:%S\n", time.localtime())
        if is_lvm:
            if time_output_path is not None:
                save_sample_to_lvm(time_output_path, data, file_name, sample_len)
            if fft_output_path is not None:
                fft_sample_len = sample_len // 2
                save_sample_to_lvm(fft_output_path, fft(data), file_name, fft_sample_len)
            if cepstrum_output_path is not None:
                cepstrum_data = cepstrum(data)
                save_sample_to_lvm(cepstrum_output_path, cepstrum_data, file_name, sample_len)
            if wavelet_cA_output_path is not None:
                ca, cd = wavelet(data, 'db2')
                save_sample_to_lvm(wavelet_cA_output_path, ca, file_name, sample_len)
                save_sample_to_lvm(wavelet_cD_output_path, ca, file_name, sample_len)
            if wavelet_cA_cepstrum_output_path is not None:
                ca_ceps, cd_ceps = wavelet_cepstrum(data, 'db2')
                save_sample_to_lvm(wavelet_cA_cepstrum_output_path, ca_ceps, file_name, sample_len)
                save_sample_to_lvm(wavelet_cD_cepstrum_output_path, cd_ceps, file_name, sample_len)
            if wavelet_filter_output_path is not None:
                wfilter = wavelet_filter(data, 'db2')
                save_sample_to_lvm(wavelet_filter_output_path, wfilter, file_name, sample_len)
            # if compressive_sensing_output_path is not None:
                # csensing = compressive_sensing(data)
                # save_sample_to_lvm(compressive_sensing_output_path, csensing, file_name, sample_len)
            if stft_output_path is not None:
                f, t, stft_sample = stft(data)
                save_2d_sample_to_lvm(stft_output_path, stft_sample, file_name)
        else:
            # 将数据分成k个npy
            per_len = math.ceil(len(data) / n)
            for k in range(n):
                time_data = data[k * per_len:(k + 1) * per_len]
                if time_output_path is None:
                    break
                time_output_file_path = os.path.join(time_output_path, "{}_{}.npy".format(file_name, str(k)))
                np.save(time_output_file_path, time_data)
                if fft_output_path is not None:
                    fft_output_file_path = os.path.join(fft_output_path, "{}_{}.npy".format(file_name, str(k)))
                    np.save(fft_output_file_path, fft(time_data))
                if cepstrum_output_path is not None:
                    cepstrum_output_file_path = os.path.join(cepstrum_output_path,
                                                             "{}_{}.npy".format(file_name, str(k)))
                    np.save(cepstrum_output_file_path, cepstrum(time_data))
                if wavelet_cA_output_path is not None:
                    wavelet_cA_output_file_path = os.path.join(wavelet_cA_output_path,
                                                               "{}_{}.npy".format(file_name, str(k)))
                    wavelet_cD_output_file_path = os.path.join(wavelet_cD_output_path,
                                                               "{}_{}.npy".format(file_name, str(k)))
                    ca, cd = wavelet(time_data, 'db2')
                    np.save(wavelet_cA_output_file_path, ca)
                    np.save(wavelet_cD_output_file_path, cd)
                if wavelet_cA_cepstrum_output_path is not None:
                    wavelet_cA_cepstrum_output_file_path = os.path.join(wavelet_cA_cepstrum_output_path,
                                                                        "{}_{}.npy".format(file_name, str(k)))
                    wavelet_cD_cepstrum_output_file_path = os.path.join(wavelet_cD_cepstrum_output_path,
                                                                        "{}_{}.npy".format(file_name, str(k)))
                    ca_ceps, cd_ceps = wavelet_cepstrum(time_data, 'db2')
                    np.save(wavelet_cA_cepstrum_output_file_path, ca_ceps)
                    np.save(wavelet_cD_cepstrum_output_file_path, cd_ceps)
                if wavelet_filter_output_path is not None:
                    wavelet_filter_output_file_path = os.path.join(wavelet_filter_output_path,
                                                                   "{}_{}.npy".format(file_name, str(k)))
                    wfilter = wavelet_filter(time_data, 'db2')
                    np.save(wavelet_filter_output_file_path, wfilter)
                # if compressive_sensing_output_path is not None:
                #     compressive_sensing_output_file_path = os.path.join(compressive_sensing_output_path,
                #                                                         "{}_{}.npy".format(file_name, str(k)))
                #     csensing = compressive_sensing(time_data)
                #     np.save(compressive_sensing_output_file_path, csensing)
                if stft_output_path is not None:
                    stft_output_file_path = os.path.join(stft_output_path, "{}_{}.npy".format(file_name, str(k)))
                    f, t, stft_sample = stft(time_data)
                    np.save(stft_output_file_path, stft_sample)

        file.close()
        logger.info('[Jump] Finished ' + file_name)


def lvm_change_to_npy(data_dir, time_save_path, fft_save_path=None, cepstrum_save_path=None, wavelet_save_path=None,
                      wavelet_cepstrum_save_path=None, wavelet_filter_save_path=None,
                      compressive_sensing_save_path=None, stft_save_path=None,
                      sampling_rate=None, refresh_rate=None, is_lvm=True, is_normalization=False, is_resample=True,
                      sample_length=16348):
    # 创建预处理后数据存放的文件目录
    mkdir_recursively(time_save_path)
    if fft_save_path is not None:
        mkdir_recursively(fft_save_path)
    if stft_save_path is not None:
        mkdir_recursively(stft_save_path)
    # sub_dir 当前目录下的所有文件与文件夹
    for sub_dir in os. listdir(data_dir):
        sub_dir_path = os.path.join(data_dir, sub_dir)
        # 数据目录包含子文件夹
        if os.path.isdir(sub_dir_path):
            new_time_output_path = os.path.join(time_save_path, sub_dir)
            if fft_save_path is not None:
                new_fft_output_path = os.path.join(fft_save_path, sub_dir)
            else:
                new_fft_output_path = None
            if cepstrum_save_path is not None:
                new_cepstrum_output_path = os.path.join(cepstrum_save_path, sub_dir)
            else:
                new_cepstrum_output_path = None
            if wavelet_save_path is not None:
                new_wavelet_cA_output_path = os.path.join(wavelet_save_path + "_cA", sub_dir)
                new_wavelet_cD_output_path = os.path.join(wavelet_save_path + "_cD", sub_dir)
            else:
                new_wavelet_cA_output_path = None
                new_wavelet_cD_output_path = None
            if wavelet_cepstrum_save_path is not None:
                new_wavelet_cA_cepstrum_output_path = os.path.join(wavelet_cepstrum_save_path + '_cA', sub_dir)
                new_wavelet_cD_cepstrum_output_path = os.path.join(wavelet_cepstrum_save_path + '_cD', sub_dir)
            else:
                new_wavelet_cA_cepstrum_output_path = None
                new_wavelet_cD_cepstrum_output_path = None
            if wavelet_filter_save_path is not None:
                new_wavelet_filter_output_path = os.path.join(wavelet_filter_save_path, sub_dir)
            else:
                new_wavelet_filter_output_path = None
            if compressive_sensing_save_path is not None:
                new_compressive_sensing_output_path = os.path.join(compressive_sensing_save_path, sub_dir)
            else:
                new_compressive_sensing_output_path = None
            if stft_save_path is not None:
                new_stft_output_path = os.path.join(stft_save_path, sub_dir)
            else:
                new_stft_output_path = None

            # 创建路径
            if not os.path.exists(new_time_output_path):
                os.makedirs(new_time_output_path)
            if new_fft_output_path is not None and not os.path.exists(new_fft_output_path):
                os.makedirs(new_fft_output_path)
            if new_cepstrum_output_path is not None and not os.path.exists(new_cepstrum_output_path):
                os.makedirs(new_cepstrum_output_path)
            if new_wavelet_cA_output_path is not None and not os.path.exists(new_wavelet_cA_output_path):
                os.makedirs(new_wavelet_cA_output_path)
                os.makedirs(new_wavelet_cD_output_path)
            if new_wavelet_cA_cepstrum_output_path is not None and not os.path.exists(
                    new_wavelet_cA_cepstrum_output_path):
                os.makedirs(new_wavelet_cA_cepstrum_output_path)
                os.makedirs(new_wavelet_cD_cepstrum_output_path)
            if new_wavelet_filter_output_path is not None and not os.path.exists(new_wavelet_filter_output_path):
                os.makedirs(new_wavelet_filter_output_path)
            if new_compressive_sensing_output_path is not None and not os.path.exists(
                    new_compressive_sensing_output_path):
                os.makedirs(new_compressive_sensing_output_path)
            if new_stft_output_path is not None and not os.path.exists(new_stft_output_path):
                os.makedirs(new_stft_output_path)
            path = sub_dir_path
        else:
            # 数据目录中的文件
            path = data_dir
            new_time_output_path = time_save_path
            new_fft_output_path = fft_save_path
            new_cepstrum_output_path = cepstrum_save_path
            new_stft_output_path = stft_save_path
            if wavelet_cepstrum_save_path is None:
                new_wavelet_cA_output_path = wavelet_save_path
                new_wavelet_cD_output_path = wavelet_save_path
            else:
                new_wavelet_cA_output_path = wavelet_save_path + '_cA'
                new_wavelet_cD_output_path = wavelet_save_path + '_cD'
            if wavelet_cepstrum_save_path is None:
                new_wavelet_cA_cepstrum_output_path = wavelet_cepstrum_save_path

                new_wavelet_cD_cepstrum_output_path = wavelet_cepstrum_save_path
            else:
                new_wavelet_cA_cepstrum_output_path = wavelet_cepstrum_save_path + '_cA'
                new_wavelet_cD_cepstrum_output_path = wavelet_cepstrum_save_path + '_cD'
            new_wavelet_filter_output_path = wavelet_filter_save_path
            new_compressive_sensing_output_path = compressive_sensing_save_path
        if sample_length is not None:
            sample_len = sample_length
        else:
            sample_len = math.ceil(calculate_sample_len(sampling_rate, refresh_rate))
        for file_name in os.listdir(path):
            lvm_to_npy(file_name, path, new_time_output_path, new_fft_output_path, new_cepstrum_output_path,
                       new_wavelet_cA_output_path,
                       new_wavelet_cD_output_path, new_wavelet_cA_cepstrum_output_path,
                       new_wavelet_cD_cepstrum_output_path,
                       new_wavelet_filter_output_path, new_compressive_sensing_output_path,
                       new_stft_output_path,
                       sample_len=sample_len, is_lvm=is_lvm, is_normalization=is_normalization, is_resample=is_resample)


# 复数取模
def complex_mod(x, y):
    return math.sqrt(math.pow(x, 2) + math.pow(y, 2))


# 傅里叶变换
def fft(train_data):
    result = []
    # imag_result = []
    for data in train_data:
        fft_result = np.fft.fft(data)
        data = []
        # imag = []
        for i in range(len(fft_result) // 2):
            num = fft_result[i]
            data.append(complex_mod(num.real, num.imag))
            # imag.append(num.imag)
        result.append(data)
        # imag_result.append(imag)
    return np.array(result)


def real_cepstrum(x, n=None):
    """实倒谱计算

    """
    # spectrum = np.fft.fft(x, n=n)
    # 避免log计算后出现无穷大的数值
    spectrum = np.fft.fft(x, n=n) + 1e-5
    ceps = np.fft.ifft(np.log(np.abs(spectrum))).real
    return ceps


def cepstrum(train_data):
    """倒谱

    """
    result = []
    for data in train_data:
        result.append(real_cepstrum(data))
    return np.array(result)


def wavelet(train_data, wave_name):
    """小波变换
    """
    result_ca = []
    result_cd = []
    for data in train_data:
        c_a, c_d = pywt.dwt(data, wave_name)
        cA = pywt.idwt(c_a, None, wave_name, 'smooth')
        cD = pywt.idwt(None, c_d, wave_name, 'smooth')
        result_ca.append(cA)
        result_cd.append(cD)
    return np.array(result_ca), np.array(result_cd)


def wavelet_cepstrum(train_data, wave_name):
    """
    小波变换+倒谱
    """
    result_ca_ceps = []
    result_cd_ceps = []
    for data in train_data:
        c_a, c_d = pywt.dwt(data, wave_name)
        cA = pywt.idwt(c_a, None, wave_name, 'smooth')
        cD = pywt.idwt(None, c_d, wave_name, 'smooth')
        cA = real_cepstrum(cA)
        cD = real_cepstrum(cD)
        result_ca_ceps.append(cA)
        result_cd_ceps.append(cD)
    return np.array(result_ca_ceps), np.array(result_cd_ceps)


def wavelet_filter(train_data, wave_name):
    ca = []
    cd = []
    result_data = []
    w = pywt.Wavelet(wave_name)  # 选用小波基函数
    for a in train_data:
        for i in range(4):
            (a, d) = pywt.dwt(a, w)
            ca.append(a)  # 最终使用ca[3]
            cd.append(d)
        # 通过阈值法，对ca进行阈值选择(须修改)
        sigmod = (np.median(abs(ca[3])) / 0.6475)
        T = sigmod * math.sqrt(2 * math.log(len(train_data), 10))
        lamda = T / (math.log(math.exp(1) + 2 * (len(ca[3]) - 1)))
        # 使用阈值处理函数
        ca[3] = pywt.threshold(ca[3], lamda, mode='soft', substitute=8 * lamda)
        coeff_list = [np.array(ca[3]), np.array(cd[3]), np.array(cd[2]), np.array(cd[1]), np.array(cd[0])]
        new_data = pywt.waverec(coeff_list, wave_name)
        result_data.append(new_data)
    return np.array(result_data)


# def compressive_sensing(train_data):
#     """
#     压缩感知
#     """
#     compressive_data = []
#     for data in train_data:
#         data_length = len(data)
#         m = int(data_length // 12.5)  # 10% sample
#         ri = np.random.choice(data_length, m, replace=False)
#         ri.sort()
#         sample_data = data[ri]
#         A = spfft.idct(np.identity(data_length), norm='ortho', axis=0)
#         A = A[ri]
#
#         # do L1 optimization,
#         vx = cvx.Variable(data_length)
#         objective = cvx.Minimize(cvx.norm(vx, 1))
#         constraints = [A @ vx == sample_data]
#         prob = cvx.Problem(objective, constraints)
#         result = prob.solve(solver='SCS', verbose=True)
#         compressive_data.append(vx.value)
#     return np.array(compressive_data)

def stft(train_data):
    result = []
    for data in train_data:
        f, t, stft_result = sig.stft(data, fs=1.0, window='hann', nperseg=256, noverlap=128)
        data_i = []
        for i in stft_result:
            data_j = []
            for j in i:
                data_j.append(complex_mod(j.real, j.imag))
            data_i.append(data_j)
        result.append(data_i)
    return f, t, np.array(result)


if __name__ == '__main__':
    logger = get_logger('change')

    lvm_change_to_npy('./data/two_channel',
                      time_save_path='./data/test_two_channel_test_TIME',
                      fft_save_path='./data/test_two_channel_test_FFT',
                      stft_save_path='./data/test_two_channel_test_STFT',
                      # cepstrum_save_path='./data/220629_PL_RESAMPLE_CEPSTRUM_LVM',
                      # wavelet_filter_save_path='./data/airplane_cat_WAVELET',
                      is_lvm=True,
                      is_normalization=False,
                      is_resample=True,
                      sample_length=16384)

    # npy用于训练， lvm样本用于测试
    # 250M采样率将为1M，sample_length设置为16384

    pass

