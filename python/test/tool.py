import os
import argparse


def convert_slashes_in_directory(root_dir, output_file=None):
    """
    遍历指定目录及其所有子目录，将所有文件的绝对路径中的反斜杠转换为正斜杠。

    Args:
        root_dir (str): 需要处理的根目录路径。
        output_file (str, optional): 用于保存结果的输出文件名。如果为 None，则只在控制台打印。
    """
    # 检查输入的路径是否存在
    if not os.path.isdir(root_dir):
        print(f"错误：目录 '{root_dir}' 不存在或不是一个有效的目录。")
        return

    converted_paths = []
    # os.walk 会遍历目录树
    for dirpath, _, filenames in os.walk(root_dir):
        for filename in filenames:
            # 构造文件的完整绝对路径
            full_path = os.path.join(dirpath, filename)

            # 将反斜杠 '\' 替换为正斜杠 '/'
            converted_path = full_path.replace('\\', '/')
            converted_paths.append(converted_path)

            # 在控制台打印转换后的路径
            print(converted_path)

    # 如果指定了输出文件，则将结果写入文件
    if output_file:
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                for path in converted_paths:
                    f.write(path + '\n')
            print(f"\n成功！所有转换后的路径已保存到文件：'{output_file}'")
        except IOError as e:
            print(f"\n错误：无法写入文件 '{output_file}'。原因: {e}")


if __name__ == "__main__":
    # --- 使用说明 ---
    # 1. 修改下面的 `target_directory` 为你想要处理的文件夹路径。
    #    - Windows 示例: r"C:\Users\luda403\Desktop\91数据"
    #    - 注意路径前面的 'r'，它可以防止反斜杠被误解为转义字符。
    # 2. (可选) 修改 `output_filename` 来指定保存结果的文件名。如果不想保存，可以设为 None。

    # --- 配置区域 ---
    target_directory = r"C:\Users\luda403\Desktop\新建文件夹"   # <--- 在这里修改为你需要处理的文件夹路径
    output_filename = "converted_paths.txt"  # <--- 在这里设置输出文件名，或设为 None

    print(f"开始处理目录：'{target_directory}'...")
    convert_slashes_in_directory(target_directory, output_filename)
    print("处理完成。")