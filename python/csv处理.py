import os
import pandas as pd


def split_csv_recursively(source_folder, dest_folder, chunk_size=50000):
    """
    递归地遍历源文件夹，找到所有CSV文件，并将它们按指定行数（chunk_size）
    分割成多个小文件，存放到目标文件夹中，同时保持原始的目录结构。

    Args:
        source_folder (str): 包含CSV文件的源文件夹路径。
        dest_folder (str): 用于存放分割后文件的目标文件夹路径。
        chunk_size (int): 每个小文件的最大行数。
    """
    # 检查源文件夹是否存在
    if not os.path.isdir(source_folder):
        print(f"错误：源文件夹 '{source_folder}' 不存在。")
        return

    # 检查并创建目标文件夹
    if not os.path.exists(dest_folder):
        os.makedirs(dest_folder)
        print(f"已创建目标文件夹：'{dest_folder}'")

    print("=" * 50)
    print(f"开始处理，源文件夹：'{source_folder}'")
    print(f"目标文件夹：'{dest_folder}'")
    print(f"每个文件将被分割成 {chunk_size} 行为一块。")
    print("=" * 50)

    # os.walk会递归遍历所有子目录和文件
    for root, dirs, files in os.walk(source_folder):
        for filename in files:
            # 检查文件是否为CSV格式
            if filename.lower().endswith('.csv'):
                source_file_path = os.path.join(root, filename)

                # --- 保持目录结构 ---
                # 计算相对于源文件夹的路径，并创建对应的目标子文件夹
                relative_path = os.path.relpath(root, source_folder)
                target_subdir = os.path.join(dest_folder, relative_path)

                if not os.path.exists(target_subdir):
                    os.makedirs(target_subdir)

                print(f"\n正在处理文件: {source_file_path}")

                try:
                    # --- 分块读取和写入 ---
                    # 使用pandas的chunksize功能，避免一次性加载整个文件到内存
                    file_counter = 0
                    csv_iterator = pd.read_csv(
                        source_file_path,
                        chunksize=chunk_size,
                        header=0,  # 将第一行作为表头
                        encoding='utf-8'  # 你可以根据你的文件编码修改，例如 'gbk'
                    )

                    # 获取不带扩展名的原始文件名
                    base_filename = os.path.splitext(filename)[0]

                    for chunk in csv_iterator:
                        file_counter += 1

                        # 构建新的文件名和完整路径
                        new_filename = f"{base_filename}_part_{file_counter}.csv"
                        new_file_path = os.path.join(target_subdir, new_filename)

                        # 将数据块保存到新的CSV文件
                        # index=False 表示不将pandas的行索引写入文件
                        # header=True 表示为每个小文件都写入表头
                        chunk.to_csv(new_file_path, index=False, header=True, encoding='utf-8')

                        print(f"  已保存: {new_file_path} ({len(chunk)}行)")

                    if file_counter == 0:
                        print("  文件为空或只有表头，未生成新文件。")

                except Exception as e:
                    print(f"  处理文件 {source_file_path} 时发生错误: {e}")

    print("\n" + "=" * 50)
    print("所有文件处理完毕！")
    print("=" * 50)


if __name__ == '__main__':
    # --- 请在这里配置你的文件夹路径 ---

    # 1. 源文件夹：存放原始CSV文件的文件夹
    # Windows示例: 'C:\\Users\\YourUser\\Desktop\\data'
    # macOS/Linux示例: '/Users/youruser/Desktop/data'
    source_directory = r'C:\Users\luda403\Desktop\8-3示波器\示波器'

    # 2. 目标文件夹：用于存放分割后CSV文件的新文件夹
    # Windows示例: 'C:\\Users\\YourUser\\Desktop\\output_data'
    # macOS/Linux示例: '/Users/youruser/Desktop/output_data'
    destination_directory = r"C:\Users\luda403\Desktop\8-3示波器\8-3示波器切割2"

    # 运行主函数，设置每个分割文件为50000行
    split_csv_recursively(source_directory, destination_directory, chunk_size=50000)
