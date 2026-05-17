# -*- coding: utf-8 -*-
"""
调用 FastAPI 接口 POST /predict/cable_type_batch 的演示脚本（含中文注释）
- 向服务发送 JSON 请求体：{"iq_file_paths": ["C:\\path\\to\\a.iq", ...]}
- 打印服务端返回的每个文件分析结果

用法（Windows CMD）：
  python call_cable_type_batch_demo.py ^
      --url http://127.0.0.1:8000/predict/cable_type_batch ^
      C:\path\to\a.iq C:\path\to\b.iq

注意：
- 运行前请确保 FastAPI 服务已启动且该接口可用。
- 如果路径中包含中文或空格，本脚本已使用 UTF-8 且 JSON 序列化为 UTF-8 字节发送，通常无需额外处理。
"""
from __future__ import annotations
import argparse
import json
import os
from typing import List, Any

import requests


def pretty(obj: Any) -> str:
    """将对象友好地格式化为 JSON 字符串（尽量保持中文不转义）。"""
    try:
        return json.dumps(obj, ensure_ascii=False, indent=2)
    except Exception:
        return str(obj)


def main():
    # 1) 解析命令行参数
    parser = argparse.ArgumentParser(description="调用 /predict/cable_type_batch 接口，传入多个 IQ 文件路径。")
    parser.add_argument("paths", nargs="+", help="一个或多个 .iq 文件路径")
    parser.add_argument("--url", default="http://127.0.0.1:8000/predict/cable_type_batch",
                        help="接口地址 (默认: %(default)s)")
    parser.add_argument("--timeout", type=int, default=300, help="请求超时时间（秒），默认 300")
    parser.add_argument("--skip-missing", action="store_true", help="若文件不存在则跳过，不发送到服务端")
    args = parser.parse_args()

    # 2) 规范化路径，并根据开关选择是否跳过缺失文件
    send_paths: List[str] = []
    for p in args.paths:
        p = os.path.abspath(p)
        if not os.path.exists(p):
            msg = f"[WARN] 文件不存在: {p}"
            if args.skip_missing:
                print(msg + " (已跳过)")
                continue
            else:
                print(msg + " (仍会发送至服务端，可能返回错误条目)")
        send_paths.append(p)

    if not send_paths:
        print("没有可发送的有效路径，程序结束。")
        return

    # 3) 组装请求体与请求头
    payload = {"iq_file_paths": send_paths}
    headers = {"Content-Type": "application/json"}

    print("POST", args.url)
    print("Payload:")
    print(pretty(payload))

    # 4) 发起 HTTP POST 请求（以 UTF-8 字节发送，避免中文路径问题）
    try:
        resp = requests.post(
            args.url,
            headers=headers,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            timeout=args.timeout,
        )
    except requests.RequestException as e:
        print(f"请求失败: {e}")
        return

    # 5) 打印 HTTP 状态码，并处理非 200 情况
    print(f"HTTP {resp.status_code}")
    if resp.status_code != 200:
        try:
            print(pretty(resp.json()))
        except Exception:
            print(resp.text)
        return

    # 6) 解析返回 JSON
    try:
        data = resp.json()
    except Exception as e:
        print(f"解析 JSON 响应失败: {e}")
        print(resp.text)
        return

    # 7) 原样打印响应体
    print("\nResponse:")
    print(pretty(data))

    # 8) 简要汇总：每个文件的最终判定/错误信息
    print("\nSummary:")
    for item in data:
        file_path = item.get("file_path")
        total_slices = item.get("total_slices")
        final_prediction = item.get("final_prediction")
        error = item.get("error")
        if error:
            print(f"- {file_path}: 失败 -> {error}")
        else:
            print(f"- {file_path}: {final_prediction} (slices={total_slices})")


if __name__ == "__main__":
    # 入口：解析参数并调用主逻辑
    main()
