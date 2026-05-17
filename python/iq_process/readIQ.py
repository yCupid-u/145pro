import numpy as np

# 打开二进制文件
file_name = r"D:\download\xmz\代码\sm\中\iq_data\sm200c_iq_20250626_164521\iq_capture_0000.bin"
with open(file_name, "rb") as file:
    # 读取文件内容
    iq_data = np.fromfile(file, dtype=np.float32)

# 将IQ数据分离为实部和虚部
num_samples = len(iq_data) // 2
I = iq_data[0::2]  # 实部
Q = iq_data[1::2]  # 虚部

# 打印前10个IQ样本
print("I:", I[:10])
print("Q:", Q[:10])