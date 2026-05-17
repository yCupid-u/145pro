# -*- coding: utf-8 -*-
"""
这是一个用于调用去噪服务 API 的客户端函数示例。

功能:
1. 定义一个函数 `call_denoising_api`，接收 `file_path` 和 `model_type` 参数。
2. 该函数会向指定的 API 地址发送一个 POST 请求。
3. 打印从服务器返回的 JSON 数据。
4. 包含一个可以直接运行的示例。

如何使用:
1. 确保 `web28.py` 服务正在运行。
2. 确保已安装 `requests` 库:
   pip install requests
3. 根据需要修改 `if __name__ == "__main__":` 部分的参数。
4. 直接运行此脚本:
   python call_denoising_api.py
"""

import requests
import json

def call_denoising_api(file_path: str, model_type: str, api_url: str = "http://localhost:5000/api/feature_extraction/extract"):
    """
    调用去噪/特征提取 API。

    参数:
    - file_path (str): 需要处理的文件的绝对路径。
    - model_type (str): 使用的模型类型 (例如: 'serial', 'net', 'bfx', 'vga')。
    - api_url (str, optional): API 的完整 URL。默认为 "http://localhost:5000/api/feature_extraction/extract"。

    返回:
    - dict: 如果请求成功，返回从 API 解析后的 JSON 数据 (字典)。
    - None: 如果请求失败，返回 None。
    """
    
    # 1. 准备要发送的数据对象（字典）
    # requests 库会自动将其转换为 JSON 格式
    payload = {
        "filePath": file_path,
        "modelType": model_type
    }
    
    print(f"--- 准备调用 API ---")
    print(f"URL: {api_url}")
    print(f"发送的数据: {json.dumps(payload, indent=2)}")
    
    response = None
    try:
        # 2. 发送 POST 请求
        # - `json=payload` 会自动设置请求头 'Content-Type': 'application/json'
        # - `timeout=30` 设置请求超时时间为30秒
        response = requests.post(api_url, json=payload, timeout=30)
        
        # 3. 检查响应状态码
        # response.raise_for_status() 会在遇到 4xx 或 5xx 错误时抛出异常
        response.raise_for_status()
        
        print(f"\n--- API 调用成功 ---")
        print(f"状态码: {response.status_code}")
        
        # 4. 解析并返回 JSON 响应数据
        response_data = response.json()
        return response_data

    except requests.exceptions.RequestException as e:
        # 处理网络连接错误、超时等
        print(f"\n--- API 调用失败 ---")
        print(f"错误: 网络请求异常 - {e}")
        return None
    except json.JSONDecodeError:
        # 处理返回内容不是有效JSON的错误
        print(f"\n--- API 调用失败 ---")
        print(f"错误: 无法解析返回的 JSON 数据。")
        if response:
            print(f"收到的内容: {response.text}")
        return None

def print_formatted_response(data: dict):
    """
    以格式化的方式打印API响应，并对长数组（包括嵌套的）进行截断预览。

    参数:
    - data (dict): 从API返回的JSON数据。
    """
    '''
    
    '''

    def truncate_recursive(item):
        """递归地遍历数据结构并截断长列表。"""
        if isinstance(item, dict):
            # 如果是字典，递归处理它的每一个值
            return {key: truncate_recursive(value) for key, value in item.items()}
        elif isinstance(item, list):
            # 如果是列表，检查其长度
            if len(item) > 5:
                # 如果列表太长，截断它，并对保留的每个元素进行递归处理
                # 这可以处理列表中的列表或字典
                return [truncate_recursive(sub_item) for sub_item in item[:5]] + ["..."]
            else:
                # 如果列表不长，仅对其每个元素进行递归处理
                return [truncate_recursive(sub_item) for sub_item in item]
        else:
            # 对于所有其他数据类型（字符串、数字等），直接返回
            return item

    # 对整个响应数据应用递归截断函数
    printable_data = truncate_recursive(data)

    # 使用 json.dumps 进行格式化打印
    # - indent=2: 使用2个空格进行缩进
    # - ensure_ascii=False: 允许正确显示非ASCII字符（如中文）
    formatted_json = json.dumps(printable_data, indent=2, ensure_ascii=False)
    print(formatted_json)


# --- 主程序入口：用于演示如何调用上面的函数 ---
if __name__ == "__main__":
    # --- 请修改这里的参数来进行测试 ---
    '''
    --- 准备调用 API ---
URL: http://localhost:5000/api/feature_extraction/extract
发送的数据: {
  "filePath": "D:\\WorkSpace\\145\\projectPY\\\u5171\u4eab\\\u4e2d\\outputs\\rigol_captures\\20250908\\19200_0908_20250908_162142_129277.csv",
  "modelType": "serial"
}

--- API 调用成功 ---
状态码: 200

--- 收到响应数据 ---
返回数据格式预览:
{
  "status": "success",
  "message": "serial模型特征提取完成",
  "modelType": "serial",
  "result": {
    "input_signal": {
      "data": [
        -0.24010341662825274,
        0.05145737218556179,
        0.21075394031626055,
        -0.23882073390426825,
        -0.07820905564512329,
        "..."
      ],
      "length": 100000
    },
    "extracted_feature": {
      "data": [
        0.0,
        -0.07818323373794556,
        -0.07132473587989807,
        -0.06670185178518295,
        -0.07665584981441498,
        "..."
      ],
      "length": 100000
    },
    "original_signal": {
      "data": [
        0.9591273069381714,
        0.9386909604072571,
        0.9182546138763428,
        0.9386909604072571,
        0.9386909604072571,
        "..."
      ],
      "length": 100000
    },
    "metrics": {
      "before": {
        "snr": -0.4080839807006028,
        "mse": 0.35378920702617306,
        "psnr": 4.512554201557285,
        "si_sdr": -41.177184471691874
      },
      "after": {
        "snr": 0.36651186645030975,
        "mse": 0.29599541425704956,
        "psnr": 5.287149548530579,
        "si_sdr": -10.53357481956482
      }
    }
  }
}

Process finished with exit code 0
'''


    # 参数1: 要分析的文件路径 (请确保 Python 服务可以访问到这个路径)
    # 注意：在 Windows 上，路径分隔符建议使用 '/' 或者 '\\'

    '''
      调用去噪/特征提取 API。

      参数:
      - file_path (str): 需要处理的文件的绝对路径。
      - model_type (str): 使用的模型类型 (例如: 'serial', 'net', 'bfx', 'vga')。
      - api_url (str, optional): API 的完整 URL。默认为 "http://localhost:5000/api/feature_extraction/extract"。
      '''
    test_file_path = r"D:\WorkSpace\145\projectPY\共享\中\outputs\rigol_captures\20250908\19200_0908_20250908_162142_129277.csv"
    
    # 参数2: 模型类型
    test_model_type = "serial"
    
    # 调用函数
    result_data = call_denoising_api(file_path=test_file_path, model_type=test_model_type)
    
    # 打印返回的结果
    if result_data:
        print("\n--- 收到响应数据 ---")
        print("返回数据格式预览:")
        print_formatted_response(result_data)
    else:
        print("\n未能从 API 获取到有效数据。")
