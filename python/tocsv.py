# -*- coding: utf-8 -*-
import os
import pymysql
import re
from typing import Dict, Optional, Tuple

# ===============================================================
# 1. 配置区域 - 请根据您的环境修改
# ===============================================================

# 数据库连接配置
DB_CONFIG = {
    'host': '127.0.0.1',
    'port': 3306,
    'user': 'root',
    'password': '123456',  # <-- 修改为您的数据库密码
    'database': 'ruoyi-vue-pro',  # <-- 修改为您的数据库名
    'charset': 'utf8mb4'
}

# 要扫描的根文件夹路径
ROOT_DIRECTORY = r'C:\Users\luda403\Desktop\8-3示波器\8-3示波器切割2\net'  # <-- 修改为您的CSV文件根目录

# 默认的创建者和更新者信息
DEFAULT_CREATOR = '1'
DEFAULT_UPDATER = '1'
DEFAULT_TENANT_ID = 1


# ===============================================================
# 2. 核心功能函数
# ===============================================================

def parse_metadata_from_path(csv_file_path: str) -> Optional[Dict]:
    """
    从文件路径和文件名中解析元数据。

    !!! 这是您最需要根据实际情况修改的函数 !!!

    当前假设的文件夹结构:
    .../{signal_type}/{medium}/{文件名}.csv

    当前假设的文件名结构 (使用下划线分隔):
    ..._rate_{采样率}_len_{长度}_... .csv

    例如: D:\\data\\数据报文信号\\被复线\\rate_2000000_len_4096_snr_10.csv
    """
    try:
        # 规范化路径，替换反斜杠
        normalized_path = os.path.normpath(csv_file_path).replace('\\', '/')
        path_parts = normalized_path.split('/')

        # a. 从路径中解析: file_name, signal_type, medium
        if len(path_parts) < 3:
            print(f"  [警告] 路径太短，无法解析元数据: {csv_file_path}")
            return None

        file_name = path_parts[-1]
        medium = path_parts[-2]
        signal_type = path_parts[-3]

        # b. 从文件名中解析: sample_rate, sample_length, signal_param_value
        # 使用正则表达式查找 key_value 格式的参数
        rate_match = re.search(r'rate_(\d+\.?\d*)', file_name, re.IGNORECASE)
        length_match = re.search(r'len_(\d+)', file_name, re.IGNORECASE)

        sample_rate = float(rate_match.group(1)) if rate_match else None
        sample_length = int(length_match.group(1)) if length_match else None

        # 提取其他所有参数作为 signal_param_value
        # 移除已提取的rate和len部分，剩下的拼接起来
        remaining_name = file_name.replace(f"rate_{rate_match.group(1)}", "") if rate_match else file_name
        remaining_name = remaining_name.replace(f"len_{length_match.group(1)}", "") if length_match else remaining_name
        # 清理多余的下划线和扩展名
        params_str = re.sub(r'[_]+', '_', remaining_name).replace('.csv', '').strip('_')
        signal_param_value = params_str if params_str else None

        return {
            'file_name': file_name,
            'csv_file_path': csv_file_path,
            'signal_type': "数据报文信号",
            'medium': "网线",
            'sample_rate': 250e6,
            'sample_length': 20e3,
            'signal_param_value': "net",
            'tenant_id': DEFAULT_TENANT_ID,
            'creator': DEFAULT_CREATOR,
            'updater': DEFAULT_UPDATER
        }

    except Exception as e:
        print(f"  [错误] 解析文件路径时出错: {csv_file_path} - {e}")
        return None


def insert_record(cursor, record_data: Dict):
    """
    将单条记录插入数据库。
    """
    sql = """
    INSERT INTO denoising_csv_records (
        file_name, csv_file_path, signal_type, medium, sample_rate, 
        sample_length, signal_param_value, tenant_id, creator, updater,deleted
    ) VALUES (
        %(file_name)s, %(csv_file_path)s, %(signal_type)s, %(medium)s, %(sample_rate)s,
        %(sample_length)s, %(signal_param_value)s, %(tenant_id)s, %(creator)s, %(updater)s,0
    )
    """
    try:
        cursor.execute(sql, record_data)
    except pymysql.err.IntegrityError as e:
        # 如果有唯一约束（例如 csv_file_path），可以捕获并忽略重复插入
        print(f"  [警告] 记录可能已存在，跳过: {record_data['file_name']} - {e}")
    except Exception as e:
        print(f"  [严重错误] 数据库插入失败: {record_data['file_name']} - {e}")


def process_directory(root_dir: str, db_config: Dict):
    """
    主处理函数：遍历目录并写入数据库。
    """
    print("开始连接数据库...")
    try:
        connection = pymysql.connect(**db_config)
        print("数据库连接成功！")
    except Exception as e:
        print(f"数据库连接失败: {e}")
        return

    total_files = 0
    inserted_count = 0

    try:
        with connection.cursor() as cursor:
            print(f"\n开始扫描文件夹: {root_dir}\n" + "=" * 40)

            # 递归遍历所有子目录和文件
            for dirpath, _, filenames in os.walk(root_dir):
                for filename in filenames:
                    # 只处理.csv文件
                    if filename.lower().endswith('.csv'):
                        total_files += 1
                        full_path = os.path.join(dirpath, filename)
                        print(f"[{total_files}] 发现文件: {full_path}")

                        # 1. 解析元数据
                        metadata = parse_metadata_from_path(full_path)

                        if metadata:
                            # 2. 插入数据库
                            insert_record(cursor, metadata)
                            inserted_count += 1
                            print("  -> 已生成记录并准备插入。")
                        else:
                            print("  -> 解析失败，跳过。")

            # 提交所有事务
            connection.commit()
            print("\n" + "=" * 40 + "\n所有事务已提交！")

    finally:
        connection.close()
        print("数据库连接已关闭。")

    print("\n--- 任务总结 ---")
    print(f"共扫描到 {total_files} 个CSV文件。")
    print(f"成功解析并插入 {inserted_count} 条记录到数据库。")


# ===============================================================
# 3. 脚本入口
# ===============================================================
if __name__ == '__main__':
    # 检查路径是否存在
    if not os.path.isdir(ROOT_DIRECTORY):
        print(f"错误：指定的根目录不存在或不是一个文件夹 -> {ROOT_DIRECTORY}")
    else:
        process_directory(ROOT_DIRECTORY, DB_CONFIG)

