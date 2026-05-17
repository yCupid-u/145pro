import glob
import os
import numpy as np
from concurrent.futures import ProcessPoolExecutor
import time
# 导入核心处理模块
from 中.test.iqprocess import process_iq_segment

def process_chunk(chunk, cut_len):
    """
    使用标准处理器处理单个数据块。
    """
    num_segments = len(chunk) // (cut_len * 2)
    all_processed_data = []

    for i in range(num_segments):
        start = i * cut_len * 2
        end = (i + 1) * cut_len * 2
        segment_iq = chunk[start:end]

        processed_data = process_iq_segment(segment_iq, segment_len=cut_len)
        if processed_data is not None:
            all_processed_data.append(processed_data)

    if not all_processed_data:
        return None

    return np.concatenate(all_processed_data, axis=0)


def process_file(path, saved_path, cut_len, test_path, data_type_str):
    """处理单个IQ文件，支持指定数据类型"""
    start_time = time.time()
    cur_file_path, file_name = os.path.split(path)
    file_name, _ = file_name.rsplit('.', 1)
    path_parts = path.replace('\\', '/').split('/')
    unique_prefix = "_".join(path_parts[-3:-1]) if len(path_parts) >= 3 else "default"
    unique_file_name = f"{unique_prefix}_{file_name}"

    print(f"开始处理文件: {path} (数据类型: {data_type_str})")

    file_size = os.path.getsize(path)
    dtype = np.dtype(data_type_str)
    item_size = dtype.itemsize

    chunk_size_bytes = 500 * 1024 * 1024
    chunk_size_items = chunk_size_bytes // item_size
    if chunk_size_items % 2 != 0:
        chunk_size_items -= 1

    train_data = []
    test_data = []

    total_chunks = file_size // (chunk_size_items * item_size) + (
        1 if file_size % (chunk_size_items * item_size) else 0)

    with open(path, 'rb') as f:
        chunk_index = 0
        while True:
            chunk = np.fromfile(f, dtype=dtype, count=chunk_size_items)
            if len(chunk) == 0:
                break
            chunk_index += 1

            result = process_chunk(chunk, cut_len)
            if result is not None:
                if total_chunks > 1 and chunk_index > total_chunks * 0.9:
                    test_data.append(result)
                else:
                    train_data.append(result)

    if total_chunks == 1 and train_data:
        all_data_in_chunk = train_data[0]
        train_data.clear()
        num_samples = all_data_in_chunk.shape[0]
        split_point = int(num_samples * 0.9)
        if split_point > 0:
            train_data.append(all_data_in_chunk[:split_point])
            test_data.append(all_data_in_chunk[split_point:])
        else:
            train_data.append(all_data_in_chunk)

    if train_data:
        train_array = np.concatenate(train_data, axis=0)
        np.save(os.path.join(saved_path, f'{unique_file_name}_train.npy'), train_array)
        print(f"训练数据形状: {train_array.shape}")

    if test_data:
        test_array = np.concatenate(test_data, axis=0)
        np.save(os.path.join(test_path, f'{unique_file_name}_test.npy'), test_array)
        print(f"测试数据形状: {test_array.shape}")

    elapsed_time = time.time() - start_time
    print(f"文件 {unique_file_name} 处理完成，用时 {elapsed_time:.2f} 秒")


def generate_datasets(path, saved_path, test_path, sample_length, data_type_str):
    """
    主函数，用于生成数据集。
    """
    if data_type_str not in ['float32', 'int16']:
        raise ValueError("data_type_str must be 'float32' or 'int16'")

    if not os.path.exists(saved_path): os.makedirs(saved_path)
    if not os.path.exists(test_path): os.makedirs(test_path)

    iq_files = glob.glob(os.path.join(path, '**', '*.iq'), recursive=True)
    print(f"找到 {len(iq_files)} 个IQ文件，将以 '{data_type_str}' 类型处理。")

    with ProcessPoolExecutor(max_workers=os.cpu_count() - 1) as executor:
        futures = [executor.submit(process_file, fp, saved_path, sample_length, test_path, data_type_str) for fp in
                   iq_files]
        for future in futures:
            future.result()


if __name__ == '__main__':
    # # --- 使用示例 ---
    # # 类别 0: COM (float32)
    generate_datasets(
        path=r'C:\Users\luda403\Desktop\91数据\com',
        saved_path=r'C:\Users\luda403\Desktop\91训练测试\训练\0',
        test_path=r'C:\Users\luda403\Desktop\91训练测试\测试\0',
        sample_length=100000,
        data_type_str='float32'
    )
    # # 类别 1: NET (int16)
    generate_datasets(
        path=r'C:\Users\luda403\Desktop\91数据\net',
        saved_path=r'C:\Users\luda403\Desktop\91训练测试\训练\1',
        test_path=r'C:\Users\luda403\Desktop\91训练测试\测试\1',
        sample_length=100000,
        data_type_str='float32'
    )
    # # 类别 2: BFX (float32)
    generate_datasets(
        path=r'C:\Users\luda403\Desktop\91数据\bfx',
        saved_path=r'C:\Users\luda403\Desktop\91训练测试\训练\2',
        test_path=r'C:\Users\luda403\Desktop\91训练测试\测试\2',
        sample_length=100000,
        data_type_str='float32'
    )
    # 类别 3: VGA ()
    generate_datasets(
        path=r"C:\Users\luda403\Desktop\91数据\vga",
        saved_path=r'C:\Users\luda403\Desktop\91训练测试\训练\3',
        test_path=r'C:\Users\luda403\Desktop\91训练测试\测试\3',
        sample_length=100000,
        data_type_str='float32'
    )
