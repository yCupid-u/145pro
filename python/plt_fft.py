import numpy as np
import matplotlib.pyplot as plt
import os

# --- 2. 辅助函数：生成示例 I/Q 文件 (如果需要) ---

def generate_sample_iq_file(file_path, sample_rate, num_samples=81920):
    """
    生成一个包含一个载波和噪声的示例I/Q文件，用于演示。
    """
    print(f"未找到示例文件 '{file_path}'，现在为您生成一个...")

    # 创建时间轴
    t = np.arange(num_samples) / sample_rate

    # 创建一个频率偏移为 200 kHz 的信号
    signal_freq_offset = 200e3
    signal = 0.5 * np.exp(1j * 2 * np.pi * signal_freq_offset * t)

    # 添加一些高斯白噪声
    noise = 0.1 * (np.random.randn(num_samples) + 1j * np.random.randn(num_samples))

    # 合成最终的复数 I/Q 数据
    iq_complex_data = (signal + noise).astype(np.complex64)

    # ---【修改点】将复数数据转换为 I, Q 交错的 float32 数组后保存 ---
    # 创建一个足够大的空数组
    interleaved_data = np.empty(iq_complex_data.size * 2, dtype=DATA_TYPE)
    # 将 I (实部) 放入偶数位
    interleaved_data[0::2] = iq_complex_data.real
    # 将 Q (虚部) 放入奇数位
    interleaved_data[1::2] = iq_complex_data.imag

    # 保存交错后的数据到文件
    interleaved_data.tofile(file_path)
    print(f"已成功生成示例文件: '{file_path}'")


# --- 3. 核心绘图函数 ---

def plot_spectrum(iq_file, sample_rate, center_freq, fft_size, window, dtype, level_offset_db=20.0, y_min_floor_db=-160.0, y_margin_db=20.0):
    """
    读取I/Q数据，执行FFT，并绘制频谱图。

    参数:
    iq_file (str): I/Q数据文件的路径。
    sample_rate (float): 采样率 (Hz)。
    center_freq (float): 中心频率 (Hz)。
    fft_size (int): FFT点数。
    window (np.array): 窗函数数组。
    dtype (numpy.dtype): I/Q数据的Numpy数据类型。
    level_offset_db (float): 参考电平偏置 (dB)。将最终纵轴值整体加/减该偏置，用于快速校准或对齐。
    y_min_floor_db (float): 纵轴下限的最小地板值 (dB)，用于扩展显示范围。
    y_margin_db (float): 在自动范围基础上额外扩展的上下边距 (dB)。
    """
    try:
        # ---【修改点】读取 I, Q 交错的数据文件 ---
        # 从文件读取交错的I/Q数据
        data_interleaved = np.fromfile(iq_file, dtype=dtype)

        # 分离 I 和 Q 分量
        data_I = data_interleaved[::2]
        data_Q = data_interleaved[1::2]

        # 将 I 和 Q 合并为复数数组
        iq_data = data_I + 1j * data_Q

        print(f"成功读取 {len(iq_data)} 个采样点。")

        # 如果数据点数不足一个FFT窗口，则无法处理
        if len(iq_data) < fft_size:
            print(f"错误: 文件中的采样点 ({len(iq_data)}) 少于FFT大小 ({fft_size})。")
            return

        # 截取数据以进行FFT处理
        iq_chunk = iq_data[:fft_size]

        # 应用窗函数
        iq_chunk_windowed = iq_chunk * window

        # 执行FFT
        fft_result = np.fft.fft(iq_chunk_windowed)

        # 将FFT结果的零频点移动到频谱中心
        fft_shifted = np.fft.fftshift(fft_result)

        # 计算幅度并转换为分贝(dB)
        # 加上一个很小的数 1e-12 来防止 log10(0) 的计算错误
        power_db_raw = 20 * np.log10(np.abs(fft_shifted) / fft_size + 1e-12)

        # ---【新增】参考电平偏置：对最终纵轴值整体加/减偏置 ---
        power_db = power_db_raw + float(level_offset_db or 0.0)

        # 创建频率轴 (单位: MHz)
        freq_axis = np.fft.fftshift(np.fft.fftfreq(fft_size, d=1 / sample_rate))
        freq_axis_mhz = (freq_axis + center_freq) / 1e6

        # --- 开始绘图 ---
        plt.figure(figsize=(12, 7))

        plt.plot(freq_axis_mhz, power_db)

        plt.title(f'信号频域图 (Spectrum)\nFFT Size: {fft_size}')
        plt.xlabel(f'频率 (MHz)')
        plt.ylabel('幅度 (dB)')

        # 设置Y轴范围：在自动范围基础上扩大显示范围
        y_min_auto = np.floor(np.min(power_db) / 10) * 10
        y_max_auto = np.ceil(np.max(power_db) / 10) * 10
        y_min = min(y_min_auto, float(y_min_floor_db)) - float(y_margin_db)
        y_max = y_max_auto + float(y_margin_db)
        plt.ylim(y_min, y_max)

        # 若偏置不为0，则在图上标注当前偏置
        if abs(level_offset_db) > 1e-9:
            x_pos = freq_axis_mhz[-1]
            y_pos = y_max
            sign = '+' if level_offset_db >= 0 else ''
            plt.text(x_pos, y_pos, f' Offset: {sign}{level_offset_db:.1f} dB',
                     color='tab:red', va='top', ha='right', backgroundcolor='white', alpha=0.8)

        plt.grid(True, which='both', linestyle='--', linewidth=0.5)
        plt.tight_layout()
        plt.show()

    except FileNotFoundError:
        print(f"错误: 文件 '{iq_file}' 未找到。")
    except Exception as e:
        print(f"处理过程中发生错误: {e}")


# --- 4. 脚本主入口 ---

if __name__ == "__main__":

    # --- 1. 用户可配置参数 ---

    # I/Q 数据文件路径
    # 注意：脚本会先检查此文件是否存在，如果不存在，则会自动生成一个用于演示。
    IQ_FILE_PATH = r"D:\WorkSpace\145\projectPY\共享\中\iq_data\com_56000_test1_1760690022256_NoNoise_20251017163350\slice_0003.iq"

    # 信号参数
    SAMPLE_RATE = 2.048e6  # 采样率 (Hz), 例如: 2.048 MHz
    CENTER_FREQ = 915e6  # 中心频率 (Hz), 例如: 915 MHz
    # ---【修改点】数据类型更改为 float32，以匹配 I, Q 交错存储的格式 ---
    DATA_TYPE = np.float32  # I/Q 数据类型, 通常是 np.float32

    # FFT (快速傅里叶变换) 参数
    FFT_SIZE = 8192  # FFT点数, 推荐为2的幂次方以提高计算效率
    WINDOW_TYPE = np.hanning(FFT_SIZE)  # 窗函数, 例如: 'hanning', 'hamming', 'blackman'。汉宁窗是常用选择。

    # 检查I/Q文件是否存在，如果不存在则生成一个
    if not os.path.exists(IQ_FILE_PATH):
        generate_sample_iq_file(IQ_FILE_PATH, SAMPLE_RATE)

    # 调用绘图函数（使用内置默认的偏置与纵轴范围设置）
    plot_spectrum(
        iq_file=IQ_FILE_PATH,
        sample_rate=SAMPLE_RATE,
        center_freq=CENTER_FREQ,
        fft_size=FFT_SIZE,
        window=WINDOW_TYPE,
        dtype=DATA_TYPE
    )
