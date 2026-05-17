# main.py
# 版本 9.1: 修正网线预测接口逻辑，对IQ集合中每个文件进行独立的切割、预测和统计
from collections import Counter
import torch.nn.functional as F
import uvicorn
# 【新方法】1. 导入base64库
import base64
from fastapi import FastAPI, HTTPException, Request, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from typing import Dict, Any, List, Optional, Tuple, Literal
import threading
import time
# --- 【修正 1】: 导入 datetime 类而不是整个模块 ---
from datetime import datetime
import os
# --- 【修正 2】: 导入 lifespan 管理器 ---
from contextlib import asynccontextmanager
import asyncio
import tempfile

# --- 新增 Rigol 示波器相关导入 ---
import pyvisa

# --- 新增 MySQL 数据库相关导入 ---
try:
    import pymysql
    import pymysql.cursors

    MYSQL_AVAILABLE = True
except ImportError:
    print("警告: 无法导入 pymysql。MySQL功能将不可用。")
    MYSQL_AVAILABLE = False

os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
from pathlib import Path
import logging

# --- 导入 cam_interface 中的 Grad-CAM 相关函数和Pydantic模型
from model.cam_interface import doSerialModel, doNetModel, doBfxModel, doVGAModel
import jieba

# --- 导入真实的设备API ---
# 确保 smdevice 包存在或已正确配置
try:
    from smdevice.sm_api import *
except ImportError:
    # 允许在没有实际设备API的情况下运行，但会警告
    print("警告: 无法导入 smdevice.sm_api。将使用模拟函数。")

# --- AI模型处理模块 ---
try:
    from serial_rec import SM, generate_serial_svg
    from Recognize_bfx import BM as BfxModel, generate_bfx_svg
    from Recognize_Network import NM as NetModel, generate_network_svg
except ImportError as e:
    print(f"错误：无法导入第二层AI模型处理模块或模型类: {e}。部分功能可能受限。")

# --- [新功能] 导入 Neo4j 连接器 ---
try:
    from Neo4j import Neo4jConnector
except ImportError:
    print("严重错误: Neo4j.py 文件未找到，知识图谱功能将不可用。")
    Neo4jConnector = None
# --- 依赖的数据处理函数 ---
import numpy as np
import pandas as pd
import torch
import torch.nn as nn

# --- [新增] 以下是 net2.py 移植过来的函数，用于网线物理特征识别 ---
import matplotlib.pyplot as plt
import matplotlib
import io

# 配置matplotlib以获得更好的图像质量
matplotlib.use('Agg')  # 使用非交互式后端
plt.ioff()  # 关闭交互模式

# 全局配置matplotlib参数
plt.rcParams.update({
    'font.size': 10,
    'axes.titlesize': 16,
    'axes.labelsize': 12,
    'xtick.labelsize': 10,
    'ytick.labelsize': 10,
    'legend.fontsize': 10,
    'figure.dpi': 100,
    'savefig.dpi': 300,
    'savefig.format': 'svg',
    'savefig.bbox': 'tight',
    'savefig.facecolor': 'white',
    'savefig.edgecolor': 'none',
    'font.family': 'sans-serif',
    'font.sans-serif': ['SimHei', 'DejaVu Sans', 'Arial Unicode MS', 'Arial'],
    'axes.unicode_minus': False,
    'text.antialiased': True,
    'patch.antialiased': True,
    'lines.antialiased': True,
})

# --- MySQL 数据库配置 ---
MYSQL_CONFIG = {
    'host': 'localhost',
    'port': 3306,
    'user': 'root',
    'password': '123456',
    'database': 'electric_iq_sample',
    'charset': 'utf8mb4',
    'cursorclass': pymysql.cursors.DictCursor if MYSQL_AVAILABLE else None
}


def get_mysql_connection():
    """获取MySQL数据库连接"""
    if not MYSQL_AVAILABLE:
        raise ImportError("pymysql 未安装，无法连接MySQL数据库")

    try:
        connection = pymysql.connect(**MYSQL_CONFIG)
        logger.info("MySQL数据库连接成功")
        return connection
    except Exception as e:
        logger.error(f"MySQL数据库连接失败: {e}")
        raise


def query_iq_samples_from_db(limit=None):
    """
    从数据库查询IQ样本信息，包括路径、信号特有字段和样本ID
    """
    if not MYSQL_AVAILABLE:
        logger.error("MySQL不可用，无法查询数据库")
        return []

    try:
        connection = get_mysql_connection()

        with connection.cursor() as cursor:
            # 查询IQ样本表
            if limit:
                sql = "SELECT * FROM electric_iq_sample LIMIT %s"
                cursor.execute(sql, (limit,))
            else:
                sql = "SELECT * FROM electric_iq_sample"
                cursor.execute(sql)

            results = cursor.fetchall()
            logger.info(f"从数据库查询到 {len(results)} 条IQ样本记录")
            return results

    except Exception as e:
        logger.error(f"查询数据库时出错: {e}")
        return []
    finally:
        if 'connection' in locals():
            connection.close()


def get_iq_sample_by_id(sample_id):
    """根据样本ID查询特定的IQ样本信息"""
    if not MYSQL_AVAILABLE:
        logger.error("MySQL不可用，无法查询数据库")
        return None

    try:
        connection = get_mysql_connection()

        with connection.cursor() as cursor:
            sql = "SELECT * FROM electric_iq_sample WHERE id = %s"
            cursor.execute(sql, (sample_id,))
            result = cursor.fetchone()

            if result:
                logger.info(f"查询到样本ID {sample_id} 的记录")
            else:
                logger.warning(f"未找到样本ID {sample_id} 的记录")

            return result

    except Exception as e:
        logger.error(f"查询样本ID {sample_id} 时出错: {e}")
        return None
    finally:
        if 'connection' in locals():
            connection.close()


def get_iq_sample_by_path(iq_file_path: str) -> Optional[Dict]:
    """根据IQ文件路径查询数据库中对应的信号特征信息"""
    if not MYSQL_AVAILABLE:
        logger.warning("MySQL不可用，无法查询信号特征")
        return None

    connection = None
    try:
        connection = get_mysql_connection()
        file_name = Path(iq_file_path).name

        with connection.cursor() as cursor:
            # 使用LIKE进行模糊匹配，匹配包含文件名的路径
            # 优先精确匹配文件名，然后是完整路径
            sql = "SELECT id, signal_special_type FROM electric_iq_sample WHERE iq_path LIKE %s ORDER BY LOCATE(%s, iq_path) DESC LIMIT 1"
            cursor.execute(sql, (f'%{file_name}%', file_name))
            result = cursor.fetchone()

            if result:
                logger.info(f"找到IQ文件 {file_name} 的数据库记录: ID={result['id']}, Type={result['signal_special_type']}")
                return result
            else:
                logger.warning(f"未找到IQ文件 {file_name} 的数据库记录")
                return None

    except Exception as e:
        logger.error(f"查询IQ文件路径 {iq_file_path} 时出错: {e}")
        return None
    finally:
        if connection:
            connection.close()


# --- 辅助函数区域 (确保这些函数在您的文件中) ---

def time2fft_net(data_I, data_Q):
    """[来自 net2.py] 将IQ数据转为频谱数据。"""
    data_complex = []
    for i, q in zip(data_I, data_Q):
        data_complex.append(complex(i, q))
    data_fft = np.fft.fftshift(np.fft.fft(np.array(data_complex)))
    mag = 20 * np.log10(abs(data_fft) + 1e-5) - 60
    return np.round(mag, 2)


def process_single_iq_file_net(file_path, dtype=np.float32):
    """[来自 net2.py] 处理单个IQ文件，返回中心频率区域的最大幅值。"""
    file_path = Path(file_path)
    if not file_path.exists():
        raise FileNotFoundError(f"文件不存在: {file_path}")

    data = np.fromfile(file_path, dtype=dtype)
    data_I = data[::2]
    data_Q = data[1::2]

    fft_result = time2fft_net(data_I, data_Q)
    fft_len = len(fft_result)

    if fft_len == 0:
        logger.warning(f"文件 {file_path.name} 为空或无法处理。")
        return None

    center_index = fft_len // 2
    start_idx = max(0, center_index - 10000)
    end_idx = min(fft_len - 1, center_index + 10000)
    range_data = fft_result[start_idx:end_idx + 1]

    if range_data.size == 0:
        logger.warning(f"文件 {file_path.name} 的频谱中心区域数据为空。")
        return None

    return range_data.max()


# --- [新] 网线预测相关辅助函数 ---
def cut_iq_file(file_path: str, cut_len: int = 100000, dtype=np.float32) -> List[np.ndarray]:
    """
    加载IQ文件并将其切割成多个片段。
    :param file_path: IQ文件路径。
    :param cut_len: 每个片段的长度 (I和Q样本对的数量)。
    :param dtype: 数据类型。
    :return: 一个包含切割后数据段 (numpy array) 的列表。
    """
    try:
        data = np.fromfile(file_path, dtype=dtype)
        # 每个样本包含I和Q，所以实际数组长度是 cut_len * 2
        segment_len_in_array = cut_len * 2
        num_segments = len(data) // segment_len_in_array

        segments = []
        for i in range(num_segments):
            start_index = i * segment_len_in_array
            end_index = (i + 1) * segment_len_in_array
            segments.append(data[start_index:end_index])
        return segments
    except Exception as e:
        logger.error(f"切割文件 {file_path} 时出错: {e}")
        return []


def process_iq_segment_net(segment_data: np.ndarray) -> Optional[float]:
    """
    处理单个IQ数据段（numpy数组），返回其中心幅值。
    """
    try:
        data_I = segment_data[::2]
        data_Q = segment_data[1::2]

        fft_result = time2fft_net(data_I, data_Q)
        fft_len = len(fft_result)

        if fft_len == 0: return None

        center_index = fft_len // 2
        start_idx = max(0, center_index - 10000)
        end_idx = min(fft_len - 1, center_index + 10000)
        range_data = fft_result[start_idx:end_idx + 1]

        return range_data.max() if range_data.size > 0 else None
    except Exception as e:
        logger.error(f"处理IQ数据段时出错: {e}")
        return None


def find_closest_percentage(new_magnitude: float, averages_db: Dict[str, float]) -> Tuple[
    Optional[str], Optional[float]]:
    """计算新幅值与数据库中哪个平均值最接近。"""
    if new_magnitude is None:
        return None, None

    min_difference = float('inf')
    best_match_percentage = None

    for percentage, avg_mag in averages_db.items():
        difference = abs(new_magnitude - avg_mag)
        if difference < min_difference:
            min_difference = difference
            best_match_percentage = percentage

    return best_match_percentage, min_difference


def generate_network_magnitude_svg(iq_file_paths: List[str], output_dir: str) -> Optional[str]:
    """
    [更新函数] 按传入IQ文件顺序展示分类效果的条形图SVG生成器。
    该函数计算每个IQ文件的中心幅值，保持原始顺序并按百分比等级分组展示分类效果。
    """
    results = []
    logger.info(f"开始处理 {len(iq_file_paths)} 个网线样本以计算中心幅值...")
    for path in iq_file_paths:
        try:
            mag = process_single_iq_file_net(path)
            results.append({"name": Path(path).name, "magnitude": mag})
            logger.info(f"文件: {Path(path).name}, 计算出的中心幅值: {mag:.2f}")
        except Exception as e:
            logger.error(f"处理文件 {path} 时出错: {e}")
            results.append({"name": Path(path).name, "magnitude": -999})  # 记录错误

    if not results:
        return None

    # 保持传入文件的原始顺序，不进行排序
    ordered_results = results  # 直接使用原始顺序

    # 动态计算百分比等级 - 按照传入顺序分配等级
    total_samples = len(ordered_results)
    logger.info(f"开始生成分类效果图表，共{total_samples}个样本，按传入顺序展示")

    # 按百分比等级分组数据 - 按传入顺序分配等级
    groups = {
        '100%': [], '80%': [], '60%': [], '40%': [], '20%': []
    }

    # 将数据按传入顺序分配到等级组中（而非按幅值排序）
    for i, res in enumerate(ordered_results):
        if total_samples == 1:
            level = 1
        else:
            # 按传入顺序分配等级：前20%为100%等级，接下来20%为80%等级，以此类推
            level = min(5, int((i * 5) / total_samples) + 1)

        percentage_levels = {1: '100%', 2: '80%', 3: '60%', 4: '40%', 5: '20%'}
        group_key = percentage_levels[level]

        # 计算在原始顺序中的位置百分比
        position_percentage = ((i + 1) / total_samples) * 100
        if position_percentage <= 20:
            pos_pct = '前20%'
        elif position_percentage <= 40:
            pos_pct = '前40%'
        elif position_percentage <= 60:
            pos_pct = '前60%'
        elif position_percentage <= 80:
            pos_pct = '前80%'
        else:
            pos_pct = '后20%'

        file_name = res['name']
        # 使用完整的文件名，不进行截断
        display_name = file_name

        groups[group_key].append({
            'name': display_name,
            'value': res['magnitude'],
            'pos_pct': pos_pct,
            'order': i + 1,
            'original_name': file_name
        })

        # 记录分类信息
        logger.info(f"文件序号{i + 1}: {file_name} -> {res['magnitude']:.2f}dB 分类等级:{group_key} 位置:{pos_pct}")

    # 使用 Matplotlib 绘制简化的列表图
    plt.rcParams['font.sans-serif'] = ['SimHei', 'DejaVu Sans', 'Arial Unicode MS']
    plt.rcParams['axes.unicode_minus'] = False
    plt.rcParams['font.size'] = 12
    plt.rcParams['savefig.dpi'] = 300
    plt.rcParams['figure.dpi'] = 100

    # 计算最长文件名，动态调整图形宽度
    max_filename_len = 0
    if ordered_results:
        max_filename_len = max(len(res['name']) for res in ordered_results)

    # 根据文件名长度和数量动态调整图形尺寸
    height = max(8, total_samples * 0.6)
    width = max(12, min(25, max_filename_len * 0.15 + 6))

    fig, ax = plt.subplots(figsize=(width, height))

    # 颜色方案
    colors = {
        '100%': '#FF4444', '80%': '#44CCAA', '60%': '#4488DD',
        '40%': '#88CC44', '20%': '#FFCC44'
    }
    percentage_levels = {1: '100%', 2: '80%', 3: '60%', 4: '40%', 5: '20%'}

    # 直接按传入顺序绘制列表
    for i, item in enumerate(ordered_results):
        y_pos = i

        # 计算当前项的性能等级
        if total_samples == 1:
            level = 1
        else:
            level = min(5, int((i * 5) / total_samples) + 1)
        group_key = percentage_levels[level]
        color = colors[group_key]

        # 绘制序号
        ax.text(-1.5, y_pos, f"#{i + 1}", ha='center', va='center', fontsize=14, fontweight='bold', color='#555555')

        # 绘制性能等级标签
        ax.text(-0.5, y_pos, group_key, ha='center', va='center', fontsize=12, fontweight='bold',
                bbox=dict(boxstyle="round,pad=0.3", facecolor=color, alpha=0.8), color='white')

        # 绘制文件名
        ax.text(0.5, y_pos, item['name'], va='center', ha='left', fontsize=11)

        # 为第一个条目（即最后选择的）添加注释
        if i == 0:
            ax.text(
                0.6 + max_filename_len * 0.08, y_pos,  # 动态计算位置
                "<-- 最后选择",
                va='center',
                ha='left',
                fontsize=10,
                color='red',
                fontweight='bold'
            )

    # 简化的坐标轴设置
    ax.set_xlim(-2, max(8, max_filename_len * 0.1 + 2))
    ax.set_ylim(-0.5, total_samples - 0.5)
    ax.set_title(f'网线样本分析结果 (共{total_samples}个样本, 按传入顺序排列)',
                 fontsize=16, fontweight='bold', pad=20)

    # 隐藏所有坐标轴和刻度
    ax.set_xticks([])
    ax.set_yticks([])
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['bottom'].set_visible(False)
    ax.spines['left'].set_visible(False)

    # Y轴从上到下显示
    ax.invert_yaxis()

    plt.tight_layout(pad=1.5)

    # 将图像保存到内存中的SVG
    svg_buffer = io.BytesIO()
    plt.savefig(svg_buffer, format='svg', dpi=300, bbox_inches='tight',
                facecolor='white', edgecolor='none', transparent=False,
                metadata={'Creator': 'Network Analysis Tool'})
    plt.close(fig)  # 关闭图形，释放内存

    svg_buffer.seek(0)

    # 读取SVG内容并进行优化
    svg_content = svg_buffer.getvalue().decode('utf-8')

    # 添加CSS样式来改善文本渲染
    css_style = """
    <style type="text/css">
    <![CDATA[
        text {
            font-family: 'SimHei', 'DejaVu Sans', 'Arial Unicode MS', 'Arial', sans-serif;
            text-rendering: optimizeLegibility;
            shape-rendering: geometricPrecision;
        }
        .labels {
            font-size: 10px;
            font-weight: normal;
        }
        .title {
            font-size: 18px;
            font-weight: bold;
        }
        .axis-label {
            font-size: 14px;
            font-weight: bold;
        }
    ]]>
    </style>
    """

    # 在SVG中插入CSS样式
    if '<defs>' in svg_content:
        svg_content = svg_content.replace('<defs>', f'<defs>{css_style}')
    else:
        svg_content = svg_content.replace('<svg', f'<svg><defs>{css_style}</defs><svg'[5:])

    # 保存优化后的SVG文件到磁盘
    svg_filename = f"network_simple_classification_{datetime.now().strftime('%Y%m%d_%H%M%S')}.svg"
    svg_filepath = os.path.join(output_dir, svg_filename)
    with open(svg_filepath, 'w', encoding='utf-8') as f:
        f.write(svg_content)

    logger.info(f"网线样本简化分类图已生成: {svg_filepath}")

    return svg_filepath


def test_percentage_calculation():
    """测试百分比计算逻辑 - 显示固定等级 + 实际百分比"""
    test_cases = [1, 5, 10, 20, 25]

    for total_samples in test_cases:
        print(f"\n=== {total_samples}个样本的百分比分布 ===")

        # 模拟分组统计
        groups = {'100%': [], '80%': [], '60%': [], '40%': [], '20%': []}

        for i in range(total_samples):
            if total_samples == 1:
                level = 1
            else:
                level = min(5, int((i * 5) / total_samples) + 1)

            percentage_levels = {1: '100%', 2: '80%', 3: '60%', 4: '40%', 5: '20%'}
            group_key = percentage_levels[level]

            # 实际排名百分比
            actual_percentage = 100.0 * (total_samples - i) / total_samples if total_samples > 1 else 100.0
            if actual_percentage >= 99.5:
                actual_pct = '100%'
            elif actual_percentage >= 1.0:
                actual_pct = f'{actual_percentage:.0f}%'
            else:
                actual_pct = '<1%'

            groups[group_key].append({
                'rank': i + 1,
                'actual_pct': actual_pct
            })

        # 显示分组结果
        print("  分组统计:")
        for level in ['100%', '80%', '60%', '40%', '20%']:
            count = len(groups[level])
            if count > 0:
                percentage = (count / total_samples) * 100
                print(f"    {level}等级: {count}个样本 ({percentage:.1f}%)")

                # 显示该组的前几个样本
                for j, item in enumerate(groups[level][:3]):
                    print(f"      - 排名{item['rank']:2d}: {item['actual_pct']}")
                if len(groups[level]) > 3:
                    print(f"      - ... 还有{len(groups[level]) - 3}个")


def test_grouped_chart_visualization():
    """测试新的分类效果图表可视化"""
    print("\n=== 测试分类效果图表可视化 ===")

    # 模拟一些测试数据 - 按传入顺序，不按性能排序
    test_data = [
        {"name": "sample_001.iq", "magnitude": -52.2},  # 序号1 -> 100%等级
        {"name": "sample_002.iq", "magnitude": -37.8},  # 序号2 -> 100%等级
        {"name": "sample_003.iq", "magnitude": -69.1},  # 序号3 -> 80%等级
        {"name": "sample_004.iq", "magnitude": -42.3},  # 序号4 -> 80%等级
        {"name": "sample_005.iq", "magnitude": -75.7},  # 序号5 -> 60%等级
        {"name": "sample_006.iq", "magnitude": -48.2},  # 序号6 -> 60%等级
        {"name": "sample_007.iq", "magnitude": -61.4},  # 序号7 -> 40%等级
        {"name": "sample_008.iq", "magnitude": -44.9},  # 序号8 -> 40%等级
        {"name": "sample_009.iq", "magnitude": -67.1},  # 序号9 -> 20%等级
        {"name": "sample_010.iq", "magnitude": -39.8},  # 序号10 -> 20%等级
    ]

    print(f"使用{len(test_data)}个测试样本 (按传入顺序)")
    print("分类分组规则:")
    print("- 100%等级: 传入顺序前20% (序号1-2)")
    print("- 80%等级: 传入顺序21%-40% (序号3-4)")
    print("- 60%等级: 传入顺序41%-60% (序号5-6)")
    print("- 40%等级: 传入顺序61%-80% (序号7-8)")
    print("- 20%等级: 传入顺序后20% (序号9-10)")

    print("\n样本详情:")
    for i, item in enumerate(test_data):
        position_percentage = ((i + 1) / len(test_data)) * 100
        if position_percentage <= 20:
            pos_pct = '前20%'
            level = '100%'
        elif position_percentage <= 40:
            pos_pct = '前40%'
            level = '80%'
        elif position_percentage <= 60:
            pos_pct = '前60%'
            level = '60%'
        elif position_percentage <= 80:
            pos_pct = '前80%'
            level = '40%'
        else:
            pos_pct = '后20%'
            level = '20%'

        print(f"  序号{i + 1:2d}: {item['name']} -> {item['magnitude']:6.1f}dB [{level}等级, {pos_pct}]")

    return test_data


def time2fft(data_I: np.ndarray, data_Q: np.ndarray):
    """
    将IQ时域数据转换为频谱数据。
    """
    if len(data_I) != len(data_Q):
        min_len = min(len(data_I), len(data_Q))
        data_I = data_I[:min_len]
        data_Q = data_Q[:min_len]
    data_complex = data_I + 1j * data_Q
    data_fft = np.fft.fftshift(np.fft.fft(data_complex))
    max_abs_fft = np.max(np.abs(data_fft))
    mag = 20 * np.log10(np.abs(data_fft) / max_abs_fft)
    return np.round(mag, 2)


# --- 日志配置 ---
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler("../capture_service.log"), logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

# --- 全局状态管理 ---
TASK_MANAGER: Dict[str, Dict[str, Any]] = {}
RIGOL_TASK_MANAGER: Dict[str, Dict[str, Any]] = {}
GLOBAL_DEVICE_HANDLE: int = -1
MODELS: Dict[str, Any] = {}
FEATURE_MODELS: Dict[str, Any] = {}
KG_driver: Optional[Neo4jConnector] = None


# 知识图谱
@asynccontextmanager
async def lifespan(app: FastAPI):
    # 应用启动时执行
    global KG_driver
    try:
        logger.info("正在加载并连接知识图谱...")
        KG_driver = Neo4jConnector("bolt://localhost:7687", "neo4j", "123456")
        logger.info("知识图谱连接成功。")
    except Exception as e:
        logger.error(f"知识图谱加载时发生严重错误: {e}", exc_info=True)
        KG_driver = None

    # 启动后台清理任务
    asyncio.create_task(cleanup_old_tasks())

    yield  # 应用在此处运行

    # 应用关闭时执行
    if KG_driver:
        KG_driver.driver.close()
        logger.info("已断开与知识图谱数据库的连接。")


async def cleanup_old_tasks():
    while True:
        try:
            current_time = datetime.now()
            expired_sm_tasks = [
                task_id for task_id, info in TASK_MANAGER.items()
                if "start_time" in info and (current_time - info["start_time"]).total_seconds() > 3600
            ]
            for task_id in expired_sm_tasks:
                del TASK_MANAGER[task_id]
                logger.info(f"已清理过期的 SM200c 任务: {task_id}")

            expired_rigol_tasks = [
                task_id for task_id, info in RIGOL_TASK_MANAGER.items()
                if "start_time" in info and (current_time - info["start_time"]).total_seconds() > 3600
            ]
            for task_id in expired_rigol_tasks:
                del RIGOL_TASK_MANAGER[task_id]
                logger.info(f"已清理过期的 Rigol 任务: {task_id}")

        except Exception as e:
            logger.error(f"清理任务时发生错误: {e}", exc_info=True)

        await asyncio.sleep(300)


# --- FastAPI 应用实例 ---
app = FastAPI(title="统一IQ信号智能分析服务", version="9.1", lifespan=lifespan)

# --- 静态文件目录配置 ---
OUTPUT_DIR = "../outputs"
os.makedirs(OUTPUT_DIR, exist_ok=True)
app.mount(f"/{OUTPUT_DIR}", StaticFiles(directory=OUTPUT_DIR), name="outputs")

# --- 【修正点】新增中文介质到模型键的映射 ---
MEDIUM_TO_MODEL_KEY = {
    '串行通信线': 'serial',
    '网线': 'net',
    '被复线': 'bfx',
    'vga线': 'vga'
}

# --- [新] 类别名称映射 (来自训练脚本) ---
CABLE_TYPE_MAPPING = {
    0: '串行通信线',
    1: '网线',
    2: '被复线',
    3: 'VGA线'
}
CLASS_MAP_REVERSE = {v: k for k, v in CABLE_TYPE_MAPPING.items()}

# --- [新] 用于预测时确定数据类型的配置 ---
CLASS_CONFIG_FOR_PREDICTION = {
    'com': {'label': 0, 'dtype': 'float32'},
    'net': {'label': 1, 'dtype': 'float32'},  # 假设训练时已统一为float32
    'bfx': {'label': 2, 'dtype': 'float32'},
    'vga': {'label': 3, 'dtype': 'float32'}
}


# --- [新] 第一层分类模型定义 (来自 predict_from_iq.py) ---
class CNN1D(nn.Module):
    def __init__(self, num_classes):
        super(CNN1D, self).__init__()
        self.layer1 = nn.Sequential(nn.Conv1d(1, 32, 5), nn.BatchNorm1d(32), nn.ReLU(), nn.MaxPool1d(2))
        self.layer2 = nn.Sequential(nn.Conv1d(32, 64, 5), nn.BatchNorm1d(64), nn.ReLU(), nn.MaxPool1d(2))
        self.flatten = nn.Flatten()
        self.fc1 = nn.Linear(64 * 2497, 128)
        self.relu = nn.ReLU()
        self.dropout = nn.Dropout(0.5)
        self.fc2 = nn.Linear(128, num_classes)

    def forward(self, x):
        out = self.layer1(x);
        out = self.layer2(out);
        out = self.flatten(out)
        out = self.fc1(out);
        out = self.relu(out);
        out = self.dropout(out)
        out = self.fc2(out)
        return out


# --- 模型路径定义 ---
FE_MODEL_BASE_PATH = "../model/noise"
MODEL_PATHS_FE = {
    "serial": os.path.join(FE_MODEL_BASE_PATH, "SerialModel/com_model_epoch70_813.pth"),
    "net": os.path.join(FE_MODEL_BASE_PATH, "NetModel/net_model_epoch512_813.pth"),
    "bfx": os.path.join(FE_MODEL_BASE_PATH, "BfxModel/model_epoch47.pth"),
    "vga": os.path.join(FE_MODEL_BASE_PATH, "VGAModel/vga_model_epoch64_813.pth"),
}
# --- 导入和加载AI模型 ---
try:
    logger.info("正在加载AI模型...")
    # --- [新] 第一层模型加载 (使用 predict_from_iq.py 的逻辑) ---
    layer1_model = CNN1D(num_classes=len(CABLE_TYPE_MAPPING))
    layer1_model.load_state_dict(torch.load("../model/pytorch_cnn_model_from_iq.pth", map_location="cpu"))
    layer1_model.eval()
    MODELS['layer1_cable_type'] = layer1_model
    logger.info("第一层分类模型 (pytorch_cnn_model_from_iq.pth) 加载成功!")

    # --- 第二层模型加载 ---
    serial_model = SM()
    serial_model.load_state_dict(torch.load("../model/secondLayer/com/com_model8-3.pt", map_location="cpu"))
    serial_model.eval()
    MODELS['layer2_serial'] = serial_model
    logger.info("串行线模型 (com_model8-3.pt) 加载成功!")

    bfx_model = BfxModel()
    bfx_model.load_state_dict(torch.load("../model/secondLayer/bfx/bfx_model_155pv8-3.pt", map_location="cpu"))
    bfx_model.eval()
    MODELS['layer2_bfx'] = bfx_model
    logger.info("被复线模型 (bfx_model_155pv8-3.pt) 加载成功!")

    net_model = NetModel()
    net_model.load_state_dict(torch.load("model/secondLayer/net/net2.pt", map_location="cpu"))
    net_model.eval()
    MODELS['layer2_network'] = net_model
    logger.info("网线模型 (NetModel/SE_5fold_new.pt) 加载成功!")

    # 加载特征提取（去噪）模型
    for model_name, model_path in MODEL_PATHS_FE.items():
        if os.path.exists(model_path):
            FEATURE_MODELS[model_name] = torch.load(model_path, map_location="cpu")
            FEATURE_MODELS[model_name].eval()
            logger.info(f"特征提取模型 '{model_name}' ({model_path}) 加载成功!")
        else:
            logger.error(f"特征提取模型文件未找到: {model_path}")

except Exception as e:
    logger.error(f"模型加载时发生严重错误: {e}", exc_info=True)
    if 'layer1_cable_type' not in MODELS:
        MODELS['layer1_cable_type'] = None


# ---------------------------------------------------------------------------
# Rigol 示波器控制类 (新版，带时长控制和独立文件夹保存)
# ---------------------------------------------------------------------------
class RigolMSO8204:
    """
    用于控制 Rigol MSO8204 系列示波器的类。
    封装了所有与设备交互的底层逻辑。
    """

    def __init__(self, ip='TCPIP0::192.168.1.10::INSTR', timeout=60000):
        """
        初始化控制器。
        :param ip: 示波器的 VISA 资源地址。
        :param timeout: VISA 操作的超时时间 (毫秒)。
        """
        self.ip = ip
        self.scope = None
        self.rm = None
        self.timeout = timeout
        self.sample_depth_map = {
            '1k': 1e3, '10k': 1e4, '100k': 1e5, '1M': 1e6, '10M': 1e7,
            '25M': 25e6, '50M': 5e7, '100M': 1e8, '125M': 125e6
        }
        self.save_directory = os.path.join(OUTPUT_DIR, "rigol_captures")
        if not os.path.exists(self.save_directory):
            os.makedirs(self.save_directory)
            logger.info(f"创建 Rigol 数据保存目录: {self.save_directory}")

    def device_open(self, ip: str):
        """连接到示波器。"""
        if self.scope is not None:
            logger.info("设备已连接，无需重复连接。")
            return "设备已连接，无需重复连接。"
        try:
            self.ip = ip
            logger.info(f"正在尝试连接到: {self.ip}...")
            self.rm = pyvisa.ResourceManager()
            self.scope = self.rm.open_resource(self.ip)
            self.scope.timeout = self.timeout
            self.scope.write("*RST")
            idn = self.scope.query("*IDN?")
            logger.info(f"成功连接到示波器: {idn.strip()}")
            return f"成功连接到示波器: {idn.strip()}"
        except Exception as e:
            self.scope = None
            logger.error(f"连接示波器失败: {e}")
            raise HTTPException(status_code=500, detail=f"连接示波器失败: {e}")

    def storage_waveform(self, channel: Tuple[int, ...], sample_depth: str, sample_rate: float,
                         filename: Optional[str] = None) -> Dict:
        """
        执行波形采集和存储的核心函数。
        """
        if self.scope is None:
            raise Exception("设备未连接，请先调用 /connect 接口。")

        try:
            self.scope.write(":RUN")
            self.scope.write("*CLS")
            logger.info("执行自动设置 (AUTO)...")
            self.scope.write(":AUTO")
            time.sleep(5)  # 等待 AUTO 完成

            actual_duration = self.sample_depth_map.get(sample_depth, 0) / sample_rate
            logger.info(
                f"配置采集参数: 存储深度={sample_depth}, 目标采样率={sample_rate / 1e6:.2f} MSa/s, 理论采集时长={actual_duration * 1e6:.2f} us")

            self.scope.write(":ACQ:TYPE NORMal")
            self.scope.write(f":ACQuire:MDEPth {sample_depth}")
            sample_depth_int = self.sample_depth_map.get(sample_depth)
            if sample_depth_int is None:
                raise ValueError(f"不支持的存储深度: {sample_depth}")

            scope_scale = sample_depth_int / sample_rate / 10
            self.scope.write(f":TIMebase:MAIN:SCALe {scope_scale}")
            self.scope.query("*OPC?")
            time.sleep(1)

            real_rate = float(self.scope.query(":ACQ:SRAT?"))
            logger.info(f"初始时基设置后，实际采样率: {real_rate / 1e6:.2f} MSa/s")

            MAX_ADJUSTMENTS = 5
            ACCEPTABLE_ERROR = 0.10  # 10%

            for i in range(MAX_ADJUSTMENTS):
                current_error = abs(real_rate - sample_rate) / sample_rate
                if current_error <= ACCEPTABLE_ERROR:
                    logger.info(f"当前采样率误差 ({current_error:.2%}) 在可接受范围内，停止调整。")
                    break
                logger.info(f"第 {i + 1}/{MAX_ADJUSTMENTS} 次微调采样率...")
                ratio = real_rate / sample_rate
                scope_scale *= ratio
                self.scope.write(f":TIMebase:MAIN:SCALe {scope_scale}")
                self.scope.query("*OPC?")
                time.sleep(0.5)
                real_rate = float(self.scope.query(":ACQ:SRAT?"))
                logger.info(f"微调后，实际采样率: {real_rate / 1e6:.2f} MSa/s")
            else:
                logger.warning(f"达到最大调整次数，将使用当前最接近的采样率 ({real_rate / 1e6:.2f} MSa/s) 继续。")

            trigger_channel = channel[0]
            logger.info(f"正在为通道 CHAN{trigger_channel} 设置自适应触发...")
            self.scope.write(f":MEASure:SOURce CHAN{trigger_channel}")
            self.scope.write(":TRIGger:MODE EDGE")
            self.scope.write(f":TRIGger:EDGE:SOURce CHAN{trigger_channel}")
            time.sleep(1)

            try:
                v_max_str = self.scope.query(f":MEASure:ITEM? VMAX,CHAN{trigger_channel}")
                v_min_str = self.scope.query(f":MEASure:ITEM? VMIN,CHAN{trigger_channel}")
                v_max = float(v_max_str)
                v_min = float(v_min_str)
                if v_max > 1e30 or v_min < -1e30:
                    logger.warning("测量到无效的 Vmax/Vmin 值，可能无有效信号。回退到使用通道偏移量作为触发电平。")
                    trigger_level = float(self.scope.query(f":CHAN{trigger_channel}:OFFS?"))
                else:
                    trigger_level = (v_max + v_min) / 2.0
                self.scope.write(f":TRIGger:EDGE:LEVel {trigger_level}")
                logger.info(f"自适应触发电平设置为: {trigger_level:.4f} V (Vmax: {v_max:.4f}, Vmin: {v_min:.4f})")
            except Exception as meas_e:
                logger.warning(f"自动测量 Vmax/Vmin 失败 ({meas_e})。回退到使用通道偏移量作为触发电平。")
                trigger_level = float(self.scope.query(f":CHAN{trigger_channel}:OFFS?"))
                self.scope.write(f":TRIGger:EDGE:LEVel {trigger_level}")
                logger.info(f"触发电平设置为通道偏移量: {trigger_level:.4f} V")

            logger.info("启动单次采集 (SINGLE)，等待触发...")
            self.scope.write(":SING")
            timeout_seconds = 7
            start_time = time.time()
            while True:
                trigger_status = self.scope.query(":TRIGger:STATus?").strip()
                if trigger_status == "STOP":
                    logger.info("触发成功，采集完成。")
                    break
                if time.time() - start_time > timeout_seconds:
                    logger.warning("等待触发超时，尝试强制触发 (TFORce)。")
                    self.scope.write(":TFORce")
                    time.sleep(2)  # 等待强制触发完成
                    trigger_status_after_force = self.scope.query(":TRIGger:STATus?").strip()
                    if trigger_status_after_force == "STOP":
                        logger.info("强制触发成功，采集完成。")
                        break
                    else:
                        raise TimeoutError(f"示波器触发失败。当前状态: {trigger_status_after_force}")
                time.sleep(0.2)

            results = {}
            for ch in channel:
                if ch not in (1, 2, 3, 4):
                    raise ValueError(f"不支持的通道: {ch}")
                logger.info(f"正在从通道 {ch} 读取数据...")
                self.scope.write(f":WAV:SOUR CHAN{ch}")
                self.scope.write(":WAV:MODE RAW")
                self.scope.write(":WAV:FORM WORD")
                points_to_read = int(sample_depth_int)
                self.scope.write(f":WAVeform:POINts {points_to_read}")
                data = self.scope.query_binary_values(":WAV:DATA?", datatype='h', is_big_endian=False,
                                                      container=np.array)
                logger.info(f"成功从通道 {ch} 读取 {len(data)} 个数据点。")
                y_offset = float(self.scope.query(f":CHAN{ch}:OFFS?"))
                y_ref = float(self.scope.query(":WAV:YREF?"))
                y_inc = float(self.scope.query(":WAV:YINC?"))
                v_array = (data - y_ref) * y_inc - y_offset
                results[ch] = v_array

            base_filename = filename if filename else "waveform"
            if base_filename.lower().endswith('.csv'):
                base_filename = base_filename[:-4]
            unique_suffix = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
            output_filename = f"{base_filename}_{unique_suffix}.csv"
            date_folder = datetime.now().strftime('%Y%m%d')
            folder_path = os.path.join(self.save_directory, date_folder)
            os.makedirs(folder_path, exist_ok=True)
            full_path = os.path.join(folder_path, output_filename)
            logger.info(f"正在将数据保存到唯一文件: {full_path}")
            output_data = np.column_stack(list(results.values()))
            header = ','.join([f'CH{k}' for k in results.keys()])
            np.savetxt(full_path, output_data, delimiter=",", header=header, comments='')
            self.scope.write(":RUN")
            return {
                "file_path": str(Path(full_path).absolute()),
                "channels_captured": [f"CH{k}" for k in results.keys()]
            }
        except Exception as e:
            if self.scope:
                self.scope.write(":RUN")
            logger.error(f"示波器采集或数据处理失败: {e}", exc_info=True)
            raise e

    def device_close(self):
        """关闭与示波器的连接。"""
        if self.scope:
            self.scope.close()
            self.scope = None
            logger.info("已关闭示波器资源。")
        if self.rm:
            self.rm.close()
            self.rm = None
            logger.info("已关闭 VISA 资源管理器。")
        return "已关闭示波器连接。"


RIGOL_DEVICE_INSTANCE = RigolMSO8204() if pyvisa else None


# ---------------------------------------------------------------------------
# Pydantic 模型定义
# ---------------------------------------------------------------------------
class BatchRequest(BaseModel):
    iq_file_paths: List[str]


class Layer1ResponseItem(BaseModel):
    file_path: str
    total_slices: int
    final_prediction: str
    type_counts: Dict[str, int]
    error: str = ""


class Layer2Response(BaseModel):
    svg_content: str
    message: str


class FeatureExtractRequest(BaseModel):
    file_path: str
    medium: str
    scale_factor: Optional[float] = None
    win_size: Optional[int] = None


class FeatureExtractResponse(BaseModel):
    status: str
    message: str
    file_path: str
    medium: str
    win_size: int
    data_length: int
    feature_count: int
    features: List[List[float]]


class MediumFeatureResponse(BaseModel):
    status: str
    message: str
    file_path: str
    medium: str
    selected_features: List[str]
    feature_values: List[List[float]]


class SignalData(BaseModel):
    data: List[float]
    length: int


class FeatureExtractionRequest(BaseModel):
    modelType: str = Field(..., description="模型类型: serial, net, bfx, vga")
    filePath: str = Field(..., description="待分析的CSV文件路径")


class MetricsData(BaseModel):
    snr: float = Field(..., description="信噪比 (Signal-to-Noise Ratio)")
    mse: float = Field(..., description="均方误差 (Mean Squared Error)")
    psnr: float = Field(..., description="峰值信噪比 (Peak Signal-to-Noise Ratio)")
    si_sdr: float = Field(..., description="尺度不变信噪比 (Scale-Invariant Signal-to-Distortion Ratio)")


class MetricsComparison(BaseModel):
    before: MetricsData = Field(..., description="处理前指标")
    after: MetricsData = Field(..., description="处理后指标")


class FeatureExtractionResult(BaseModel):
    input_signal: SignalData = Field(..., description="输入的带噪信号")
    extracted_feature: SignalData = Field(..., description="提取/去噪后的特征信号")
    original_signal: SignalData = Field(..., description="原始参考信号")
    metrics: MetricsComparison = Field(..., description="处理前后的性能指标对比")


class FeatureExtractionResponse(BaseModel):
    status: str = "success"
    message: str
    modelType: str
    result: FeatureExtractionResult


class GradCAMResult(BaseModel):
    input_signal: SignalData
    original_signal: SignalData
    cam_curve: SignalData


class GradCAMRequest(BaseModel):
    filePath: str
    modelType: str


class GradCAMResponse(BaseModel):
    status: str
    message: str
    modelType: str
    result: Optional[GradCAMResult] = None


class RigolConnectionRequest(BaseModel):
    ip: str = Field(default='TCPIP0::192.168.1.10::INSTR', description="示波器的 VISA 资源地址")


class RigolCaptureRequest(BaseModel):
    channel: Tuple[int, ...] = Field(..., description="要采集的通道元组，例如 (1,) 或 (1, 2)")
    sample_rate: float = Field(..., gt=0, description="目标采样率 (Hz)，例如 250e6 (表示 250 MSa/s)")
    duration_s: Optional[float] = Field(None, gt=0,
                                        description="目标采集时长 (秒)。如果提供此参数，程序将自动计算并选择合适的存储深度，此时将忽略传入的 sample_depth。")
    sample_depth: Optional[Literal['1k', '10k', '100k', '1M', '10M', '25M', '50M', '100M', '125M']] = Field(None,
                                                                                                            description="存储深度。如果在请求中未提供 duration_s，则此字段为必填。")
    filename: Optional[str] = Field(None, description="用于保存波形数据的 CSV 文件名 (不含扩展名)")
    signalType: Optional[str] = Field(None, alias="signal_type")
    medium: Optional[str] = Field(None)
    signalParamValue: Optional[str] = Field(None, alias="signal_param_value")


class CaptureParams(BaseModel):
    """定义IQ信号采集任务所需的全部参数"""
    center_freq: float = Field(..., description="中心频率 (Hz)")
    bandwidth: float = Field(..., description="带宽 (Hz)")
    duration_s: float = Field(..., description="采集时长 (秒)")
    reference_level: float = Field(..., description="参考电平 (dBm)")
    filename: str = Field(..., description="用于生成数据文件的基础文件名")
    medium: str = Field(..., description="信号传输介质")
    signal_type: str = Field(..., description="信号类型")
    rbw: Optional[float] = Field(0.0,
                                 description="分辨率带宽 (Hz)。如果设置了此参数(>0)，将忽略 sample_rate 并自动计算采样率。",
                                 example=10000.0)
    sample_rate: Optional[float] = Field(0.0, description="目标采样率 (Hz)。仅在 rbw 未设置或为0时有效。", example=20e6)
    base_dir: str = "../iq_data"
    decimation: Optional[int] = None
    device_sample_rate: Optional[float] = None
    scale_factor: Optional[float] = None


class FileMetadata(BaseModel):
    file_path: str
    file_size: int
    sample_count: int


MODEL_PROCESSORS = {
    "serial": doSerialModel,
    "net": doNetModel,
    "bfx": doBfxModel,
    "vga": doVGAModel
}


def normalize(data):
    data = data.astype(np.float32)
    y = data - np.mean(data)
    max_val = np.max(np.abs(y))
    return y / max_val if max_val > 0 else y


def split(data, sample_length=10000):
    result_data = []
    num_segments = len(data) // sample_length
    for i in range(num_segments):
        start_idx = i * sample_length
        end_idx = (i + 1) * sample_length
        result_data.append(data[start_idx:end_idx])
    return np.array(result_data)


def concatenate(denoised_data):
    if len(denoised_data) == 0: return np.array([])
    return np.concatenate(denoised_data, axis=0).flatten()


def denoise_with_model(split_data, model: torch.nn.Module):
    denoised_data = []
    for segment in split_data:
        segment_tensor = torch.from_numpy(segment).unsqueeze(0).unsqueeze(0).to(torch.float32)
        with torch.no_grad():
            denoised_segment = model(segment_tensor)
        denoised_data.append(denoised_segment.cpu().numpy().squeeze())
    return denoised_data


def data_feature(data_time, win_size):
    win_num = len(data_time) // win_size
    feature_list = []
    for i in range(win_num):
        data = data_time[i * win_size: (i + 1) * win_size]
        s = pd.Series(data)
        df_mean = data.mean()
        df_var = data.var()
        df_skew = s.skew()
        df_kurt = s.kurt()
        df_std = data.std()
        df_rms = np.sqrt(pow(df_mean, 2) + pow(df_std, 2))
        df_RMSA = ((np.sqrt(abs(data))).mean()) ** 2
        df_arv = (abs(data)).mean()
        df_VPP = max(data) - min(data)
        df_Formfactor = df_rms / df_arv if df_arv != 0 else 0
        df_Peakfactor = max(data) / df_rms if df_rms != 0 else 0
        df_Clearancefactor = df_VPP / df_RMSA if df_RMSA != 0 else 0
        df_Impulsefactor = max(data) / df_arv if df_arv != 0 else 0
        feature_list.append([df_mean, df_var, df_skew, df_kurt, df_std, df_rms, df_RMSA, df_arv, df_VPP,
                             df_Formfactor, df_Peakfactor, df_Clearancefactor, df_Impulsefactor])
    return np.array(feature_list)


def si_sdr(ref, est):
    ref_energy = np.sum(ref ** 2)
    if ref_energy == 0: return 0.0
    alpha = np.sum(est * ref) / ref_energy
    target = alpha * ref
    noise = est - target
    noise_energy = np.sum(noise ** 2)
    return 10 * np.log10(np.sum(target ** 2) / noise_energy) if noise_energy > 0 else 100.0


def calculate_metrics(noisy, clean, denoised):
    mse_before = mean_squared_error(clean, noisy)
    mse_after = mean_squared_error(clean, denoised)
    sum_sq_err_before = np.sum((noisy - clean) ** 2)
    sum_sq_err_after = np.sum((denoised - clean) ** 2)
    sum_sq_clean = np.sum(clean ** 2)
    return {
        'before': {'snr': 10 * np.log10(sum_sq_clean / sum_sq_err_before) if sum_sq_err_before > 0 else 100.0,
                   'mse': mse_before,
                   'psnr': 20 * np.log10(np.max(np.abs(clean)) / np.sqrt(mse_before)) if mse_before > 0 else 100.0,
                   'si_sdr': si_sdr(clean, noisy)},
        'after': {'snr': 10 * np.log10(sum_sq_clean / sum_sq_err_after) if sum_sq_err_after > 0 else 100.0,
                  'mse': mse_after,
                  'psnr': 20 * np.log10(np.max(np.abs(clean)) / np.sqrt(mse_after)) if mse_after > 0 else 100.0,
                  'si_sdr': si_sdr(clean, denoised)}
    }


def downsample_data(data: np.ndarray, step_size: int = 1000) -> np.ndarray:
    """
    Downsamples a NumPy array by taking a point every 'step_size' points.
    """
    if step_size <= 0:
        raise ValueError("步长（step_size）必须是正整数。")
    return data[::step_size]


def get_device_config_for_rate(target_rate: float) -> (int, int):
    target_rate_int = int(target_rate)
    NATIVE_BASE_RATE = 200e6
    LTE_BASE_RATE = 122.88e6

    if target_rate_int == 30720000:
        decimation = int(round(LTE_BASE_RATE / target_rate))
        logger.info(f"匹配到 30.72 MS/s -> 使用 LTE 基础速率模式, 抽取值为 {decimation}")
        return SM_IQ_STREAM_SAMPLE_RATE_LTE, decimation
    else:
        decimation = int(round(NATIVE_BASE_RATE / target_rate))
        logger.info(f"匹配到 {target_rate / 1e6} MS/s -> 使用 NATIVE 基础速率模式, 抽取值为 {decimation}")
        return SM_IQ_STREAM_SAMPLE_RATE_NATIVE, decimation


def save_iq_data(iq_data: np.ndarray, params: CaptureParams):
    dir_path = Path(
        params.base_dir) / f"sm200c_iq_{params.filename}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    dir_path.mkdir(parents=True, exist_ok=True)
    file_path = dir_path / f"iq_capture_{params.filename}.iq"
    try:
        with open(file_path, 'wb') as f:
            iq_data.tofile(f)
        file_size_bytes = file_path.stat().st_size
        sample_count = len(iq_data)
        logger.info(f"IQ 数据保存成功! 路径: {file_path}, 大小: {file_size_bytes / (1024 * 1024):.2f} MB")
        return {
            "file_path": str(file_path.absolute()),
            "file_size": file_size_bytes,
            "sample_count": sample_count,
            "scale_factor": params.scale_factor,
            "sample_rate": params.device_sample_rate
        }
    except Exception as e:
        logger.error(f"保存IQ数据时出错: {e}")
        raise e


def save_iq_slices(base_iq_data: np.ndarray, params: CaptureParams) -> List[FileMetadata]:
    SLICE_LENGTH = 500000
    num_slices = len(base_iq_data) // SLICE_LENGTH

    if num_slices == 0:
        logger.warning(f"采集到的总样本数({len(base_iq_data)})不足一个切片(500,000)，不保存任何文件。")
        return []

    metadata_list = []
    parent_dir_path = Path(params.base_dir) / f"{params.filename}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    parent_dir_path.mkdir(parents=True, exist_ok=True)

    logger.info(f"开始切片保存，总样本数: {len(base_iq_data)}，将生成 {num_slices} 个文件。")

    for i in range(num_slices):
        start_index = i * SLICE_LENGTH
        end_index = start_index + SLICE_LENGTH
        slice_data = base_iq_data[start_index:end_index]
        slice_filename = f"slice_{i:04d}.iq"
        file_path = parent_dir_path / slice_filename

        try:
            with open(file_path, 'wb') as f:
                slice_data.tofile(f)
            file_size_bytes = file_path.stat().st_size
            metadata_list.append(FileMetadata(
                file_path=str(file_path.absolute()),
                file_size=file_size_bytes,
                sample_count=len(slice_data)
            ))
        except Exception as e:
            logger.error(f"保存切片 {i} 到 {file_path} 时出错: {e}")
            continue

    logger.info(f"所有切片保存成功！共 {len(metadata_list)} 个文件。")
    return metadata_list


def capture_worker(task_id: str, params: CaptureParams):
    """执行IQ信号采集的核心工作线程函数"""
    global TASK_MANAGER, GLOBAL_DEVICE_HANDLE
    stop_event = TASK_MANAGER[task_id]['stop_event']
    handle = GLOBAL_DEVICE_HANDLE

    try:
        if handle == -1:
            raise Exception("设备未连接或句柄无效。请先连接设备。")

        logger.info(f"[任务 {task_id}] 开始配置采集参数...")
        FFT_SIZE = 4096
        target_sample_rate = params.sample_rate

        if hasattr(params, 'rbw') and params.rbw > 0:
            logger.info(f"[任务 {task_id}] 检测到RBW设置: {params.rbw} Hz，将基于此计算并设置采样率。")
            target_sample_rate = params.rbw * FFT_SIZE
            params.sample_rate = target_sample_rate
            logger.info(f"[任务 {task_id}] 根据RBW计算出的目标采样率: {target_sample_rate / 1e6:.2f} MHz。")

        if target_sample_rate <= 0:
            raise Exception("目标采样率无效（必须大于0）。请在请求中设置有效的 'sample_rate' 或 'rbw'。")

        base_rate_mode, calculated_decimation = get_device_config_for_rate(target_sample_rate)
        params.decimation = calculated_decimation

        status_result = sm_set_IQ_base_sample_rate(handle, base_rate_mode)
        if status_result.get('status', -1) != 0:
            raise Exception(f"设置基础采样率模式失败: {status_result}")

        status_result = sm_set_IQ_sample_rate(handle, params.decimation)
        if status_result.get('status', -1) != 0:
            raise Exception(f"设置抽取值失败: {status_result}")

        sm_set_IQ_center_freq(handle, params.center_freq)
        sm_set_IQ_bandwidth(handle, SM_TRUE, params.bandwidth)
        sm_set_ref_level(handle, params.reference_level)
        sm_configure(handle, SM_MODE_IQ_STREAMING)

        iq_params_status = sm_get_IQ_parameters(handle)
        device_actual_sample_rate = iq_params_status.get("sample_rate", 0.0)
        if device_actual_sample_rate <= 0:
            raise Exception("无法获取设备实际采样率，任务中止。")
        params.device_sample_rate = device_actual_sample_rate

        if params.bandwidth >= device_actual_sample_rate:
            logger.warning(
                f"[任务 {task_id}] 警告: 设置的带宽({params.bandwidth / 1e6:.2f} MHz) "
                f"大于或等于实际采样率({device_actual_sample_rate / 1e6:.2f} MHz)。"
                "这可能导致频谱混叠。建议将带宽设置得更小。"
            )

        total_samples = int(params.duration_s * device_actual_sample_rate)
        logger.info(
            f"任务时长: {params.duration_s}s, 实际采样率: {device_actual_sample_rate / 1e6:.2f}MHz, 总计需采集 {total_samples} 个样本。")

        if total_samples < 500000:
            logger.warning(f"总样本数({total_samples})不足一个切片(500,000)，将不会生成任何文件。")

        iq_correction_status = sm_get_IQ_correction(handle)
        params.scale_factor = iq_correction_status.get("scale", 1.0)

        all_iq_data_chunks = []
        collected_samples = 0
        chunk_size = min(total_samples, 1000000)

        while collected_samples < total_samples:
            if stop_event.is_set():
                TASK_MANAGER[task_id].update({'status': 'stopped', 'message': '任务已被用户手动停止。'})
                return

            samples_to_capture = min(chunk_size, total_samples - collected_samples)
            if samples_to_capture <= 0: break

            result = sm_get_IQ(handle, samples_to_capture, 0, False)
            if result.get("status") != 0:
                raise Exception(f"获取IQ数据失败: {result.get('message')}")

            iq_chunk_corrected = result["iq_buf"] * params.scale_factor
            all_iq_data_chunks.append(iq_chunk_corrected)

            collected_samples += len(iq_chunk_corrected)
            progress = int((collected_samples / total_samples) * 100) if total_samples > 0 else 100
            TASK_MANAGER[task_id].update({'progress': progress, 'message': f"采集中... {progress}%"})

        all_files_metadata = []
        if all_iq_data_chunks:
            final_iq_data = np.concatenate(all_iq_data_chunks)
            all_files_metadata = save_iq_slices(final_iq_data, params)

        completion_data = {
            'status': 'completed',
            'progress': 100,
            'message': f'采集成功完成，共生成 {len(all_files_metadata)} 个切片文件。',
            'files': [meta.model_dump() for meta in all_files_metadata],
            'sample_rate': params.device_sample_rate,
            'scale_factor': params.scale_factor
        }
        TASK_MANAGER[task_id].update(completion_data)

    except Exception as e:
        error_msg = f"采集过程中发生错误: {e}"
        logger.error(f"[任务 {task_id}] {error_msg}", exc_info=True)
        TASK_MANAGER[task_id].update({'status': 'failed', 'message': error_msg})
    finally:
        logger.info(f"[任务 {task_id}] 采集线程已结束。")


# [新增] Rigol 异步采集的工作线程
def rigol_capture_worker(task_id: str, request: RigolCaptureRequest):
    """
    在后台线程中执行 Rigol 示波器采集的函数。
    """
    global RIGOL_TASK_MANAGER
    logger.info(f"[Rigol 任务 {task_id}] 采集线程启动...")

    try:
        if not RIGOL_DEVICE_INSTANCE:
            raise Exception("示波器服务未初始化。")

        final_sample_depth = None
        if request.duration_s is not None:
            required_points = request.duration_s * request.sample_rate
            sorted_depths = sorted(RIGOL_DEVICE_INSTANCE.sample_depth_map.items(), key=lambda item: item[1])
            chosen_depth_key = next(
                (depth_key for depth_key, depth_value in sorted_depths if depth_value >= required_points), None)

            if chosen_depth_key is None:
                max_depth_val = sorted_depths[-1][1] if sorted_depths else 0
                raise ValueError(
                    f"请求的采集时长和采样率组合所需点数 ({required_points:.0f}) 超过了示波器最大存储深度 ({max_depth_val:.0f})。")

            final_sample_depth = chosen_depth_key
            logger.info(
                f"[Rigol 任务 {task_id}] 根据时长 {request.duration_s}s 和采样率 {request.sample_rate / 1e6:.2f}MSa/s "
                f"计算出所需点数: {required_points:.0f}。自动选择的最佳存储深度为: {final_sample_depth}。")
        elif request.sample_depth is not None:
            final_sample_depth = request.sample_depth
            logger.info(f"[Rigol 任务 {task_id}] 使用用户指定的存储深度: {final_sample_depth}。")
        else:
            raise ValueError("请求体中必须提供 'duration_s' 或 'sample_depth' 参数之一。")

        RIGOL_TASK_MANAGER[task_id].update({'status': 'running', 'message': '正在采集中...'})
        capture_result = RIGOL_DEVICE_INSTANCE.storage_waveform(
            channel=request.channel,
            sample_depth=final_sample_depth,
            sample_rate=request.sample_rate,
            filename=request.filename
        )

        RIGOL_TASK_MANAGER[task_id].update({
            'status': 'completed',
            'message': '采集成功完成。',
            'result': {
                'file_path': capture_result['file_path'],
                'channels_captured': capture_result['channels_captured'],
                'original_request': request.model_dump(by_alias=True)
            }
        })
        logger.info(f"[Rigol 任务 {task_id}] 采集成功，文件路径: {capture_result['file_path']}")

    except Exception as e:
        error_msg = f"采集过程中发生错误: {e}"
        logger.error(f"[Rigol 任务 {task_id}] {error_msg}", exc_info=True)
        RIGOL_TASK_MANAGER[task_id].update({'status': 'failed', 'message': error_msg})
    finally:
        logger.info(f"[Rigol 任务 {task_id}] 采集线程已结束。")


def process_feature_extraction(file_path: str, model: torch.nn.Module, model_type: str):
    """
    对给定的CSV文件进行特征提取（去噪），逻辑基于denoise.py脚本。
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"数据文件不存在: {file_path}")

    try:
        logger.info(f"准备从文件 '{os.path.basename(file_path)}' 读取所有行。")
        data = pd.read_csv(file_path, usecols=[0, 1])
        logger.info(f"成功读取 {len(data)} 行数据。")
        data_col0, data_col1 = np.array(data.iloc[:, 0]), np.array(data.iloc[:, 1])
    except Exception as e:
        raise ValueError(f"读取或解析CSV文件失败: {e}")

    noisy_data = normalize(data_col0)
    original_data = normalize(data_col1)

    logger.info(f"应用模型类型 '{model_type}' 特定的数据切片逻辑。")
    if model_type == 'serial':
        slice_percentage = 0.3
        original_length = len(noisy_data)
        noisy_data = noisy_data[:int(original_length * slice_percentage)]
        original_data = original_data[:int(original_length * slice_percentage)]
        logger.info(f"串行模型: 数据已从 {original_length} 点截取至 {len(noisy_data)} 点 ({slice_percentage:.0%})。")
    elif model_type in ['net', 'bfx']:
        slice_percentage1 = 0.1
        slice_percentage2 = 0.2
        original_length = len(noisy_data)
        len_after_slice1 = int(original_length * slice_percentage1)
        noisy_data = noisy_data[:len_after_slice1]
        original_data = original_data[:len_after_slice1]

        len_after_slice2 = int(len(noisy_data) * slice_percentage2)
        noisy_data = noisy_data[:len_after_slice2]
        original_data = original_data[:len_after_slice2]
        logger.info(f"网络/被复线模型: 数据已从 {original_length} 点截取至 {len(noisy_data)} 点。")
    else:
        logger.info(f"VGA或其他模型: 使用全部 {len(noisy_data)} 个数据点。")

    split_data = np.array(split(noisy_data, sample_length=10000))

    if split_data.size == 0:
        raise ValueError(f"经过切片后，剩余数据 ({len(noisy_data)}点) 不足以进行处理（需要至少10000个点）。")

    logger.info(f"数据将被切分为 {len(split_data)} 个片段进行去噪。")
    denoised_segments = denoise_with_model(split_data, model)
    denoised = concatenate(denoised_segments)
    final_len = len(denoised)
    noisy_data = noisy_data[:final_len]
    original_data = original_data[:final_len]
    metrics = calculate_metrics(noisy_data, original_data, denoised)
    downsampled_input = downsample_data(noisy_data)
    downsampled_feature = downsample_data(denoised)
    downsampled_original = downsample_data(original_data)

    return {
        "input_signal": downsampled_input,
        "extracted_feature": downsampled_feature,
        "original_signal": downsampled_original,
        "metrics": metrics
    }


# --- [新] 第一层分类核心数据处理与预测逻辑 (来自 predict_from_iq.py) ---
def process_iq_segment(segment_iq, segment_len):
    """处理单段IQ数据。该函数将IQ数据转换为频域特征，以供神经网络使用。"""
    try:
        if len(segment_iq) != segment_len * 2: return None
        complex_data = segment_iq[0::2] + 1j * segment_iq[1::2]
        fft_result = np.fft.fft(complex_data)
        fft_magnitude = np.abs(np.fft.fftshift(fft_result))
        feature_vector = fft_magnitude[::10]
        mean, std = np.mean(feature_vector), np.std(feature_vector)
        if std > 0: feature_vector = (feature_vector - mean) / std
        return feature_vector.reshape(1, 1, -1).astype(np.float32)
    except Exception as e:
        print(f"处理数据段时出错: {e}");
        return None


def process_chunk(chunk, cut_len):
    """使用与训练时相同的逻辑处理单个数据块。"""
    num_segments = len(chunk) // (cut_len * 2)
    processed_segments = [process_iq_segment(chunk[i * cut_len * 2:(i + 1) * cut_len * 2], cut_len) for i in
                          range(num_segments)]
    valid_segments = [s for s in processed_segments if s is not None]
    return np.concatenate(valid_segments, axis=0) if valid_segments else None


def guess_dtype_from_path(file_path: str) -> str:
    """根据文件路径猜测数据类型"""
    path_lower = file_path.lower()
    for class_name, config in CLASS_CONFIG_FOR_PREDICTION.items():
        if class_name in path_lower:
            return config['dtype']
    logger.warning(f"无法从路径 '{file_path}' 中识别出类别，将默认使用 float32。")
    return 'float32'


def predict_single_file_with_cnn(model, iq_file_path, device, cut_len=100000):
    """对单个IQ文件进行加载、处理和分类的完整流程。"""
    data_type_str = guess_dtype_from_path(iq_file_path)
    logger.info(f"开始处理文件: {iq_file_path} (数据类型: {data_type_str})")

    dtype = np.dtype(data_type_str)
    chunk_size_bytes = 500 * 1024 * 1024
    chunk_size_items = (chunk_size_bytes // dtype.itemsize) // 2 * 2
    processed_data_list = []
    with open(iq_file_path, 'rb') as f:
        while True:
            chunk = np.fromfile(f, dtype=dtype, count=chunk_size_items)
            if len(chunk) == 0: break
            result = process_chunk(chunk, cut_len)
            if result is not None: processed_data_list.append(result)

    if not processed_data_list: raise ValueError("处理文件后未提取到有效数据，无法分类。")

    X_predict_np = np.concatenate(processed_data_list, axis=0)
    if X_predict_np.ndim == 3: X_predict_np = X_predict_np.reshape(X_predict_np.shape[0], X_predict_np.shape[2])

    X_tensor = torch.from_numpy(X_predict_np).unsqueeze(1).to(device, dtype=torch.float32)
    logger.info(f"数据处理完成，共生成 {X_tensor.shape[0]} 个样本进行预测。")

    model.eval()
    with torch.no_grad():
        outputs = model(X_tensor)
        _, predictions_tensor = torch.max(outputs, 1)
        predictions = predictions_tensor.cpu().numpy()

    type_counter = Counter(predictions)
    final_prediction_idx = type_counter.most_common(1)[0][0]
    final_prediction_name = CABLE_TYPE_MAPPING.get(final_prediction_idx, "未知类别")

    type_counts_dict = {CABLE_TYPE_MAPPING.get(i): type_counter.get(i, 0) for i in range(len(CABLE_TYPE_MAPPING))}

    return {
        "file_path": iq_file_path,
        "total_slices": len(predictions),
        "final_prediction": final_prediction_name,
        "type_counts": type_counts_dict
    }


# --- API Endpoints ---
@app.post("/api/device/connect", tags=["设备管理"])
def connect_device_api():
    logger.info("--- 设备连接接口 /api/device/connect 被成功调用了！ ---")
    global GLOBAL_DEVICE_HANDLE
    if GLOBAL_DEVICE_HANDLE != -1:
        logger.warning("设备已连接，无需重复连接。")
        return {"status": "success", "message": "设备已连接，句柄有效。"}
    try:
        logger.info("正在尝试以网络方式连接设备...")
        status_net = sm_open_networked_device(SM_ADDR_ANY, SM_DEFAULT_ADDR, SM_DEFAULT_PORT)
        if status_net.get("status") == 0:
            GLOBAL_DEVICE_HANDLE = status_net["device"]
            logger.info(f"网络设备连接成功，句柄: {GLOBAL_DEVICE_HANDLE}")
            return {"status": "success", "message": "网络设备连接成功。"}
        logger.warning(f"网络连接失败 (代码: {status_net.get('status')})，正在尝试以USB方式连接...")
        status_usb = sm_open_device()
        if status_usb.get("status") == 0:
            GLOBAL_DEVICE_HANDLE = status_usb["device"]
            logger.info(f"USB设备连接成功，句柄: {GLOBAL_DEVICE_HANDLE}")
            return {"status": "success", "message": "USB设备连接成功。"}
        error_msg = f"所有连接方式均失败。网络错误码: {status_net.get('status')}, USB错误码: {status_usb.get('status')}"
        logger.error(error_msg)
        raise HTTPException(status_code=500, detail=error_msg)
    except Exception as e:
        logger.error(f"设备连接过程中发生未知异常: {e}", exc_info=True)
        GLOBAL_DEVICE_HANDLE = -1
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(status_code=500, detail=f"设备连接时发生内部错误: {str(e)}")


@app.post("/api/device/disconnect", tags=["设备管理"])
def disconnect_device_api():
    global GLOBAL_DEVICE_HANDLE
    if GLOBAL_DEVICE_HANDLE == -1:
        return {"status": "success", "message": "设备未连接。"}
    try:
        sm_close_device(GLOBAL_DEVICE_HANDLE)
        logger.info(f"设备句柄 {GLOBAL_DEVICE_HANDLE} 已断开。")
        GLOBAL_DEVICE_HANDLE = -1
        return {"status": "success", "message": "设备断开成功。"}
    except Exception as e:
        logger.error(f"设备断开失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"设备断开失败: {e}")


@app.post("/api/rigol/connect", tags=["示波器采集"])
def connect_rigol_device(request: RigolConnectionRequest):
    if not RIGOL_DEVICE_INSTANCE:
        raise HTTPException(status_code=500, detail="pyvisa库未安装或初始化失败，无法使用示波器功能。")
    try:
        message = RIGOL_DEVICE_INSTANCE.device_open(request.ip)
        return {"status": "connected", "message": message}
    except Exception as e:
        logger.error(f"连接 Rigol 示波器失败: {e}", exc_info=True)
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(status_code=500, detail=f"连接示波器失败: {str(e)}")


@app.post("/api/rigol/disconnect", tags=["示波器采集"])
def disconnect_rigol_device():
    if not RIGOL_DEVICE_INSTANCE:
        return {"status": "success", "message": "设备本就未连接或未初始化。"}
    try:
        message = RIGOL_DEVICE_INSTANCE.device_close()
        return {"status": "disconnected", "message": message}
    except Exception as e:
        logger.error(f"断开 Rigol 示波器连接失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"断开连接失败: {str(e)}")


@app.get("/api/rigol/status", tags=["示波器采集"])
def get_rigol_status():
    if not RIGOL_DEVICE_INSTANCE:
        return {"status": "disconnected", "message": "示波器服务未初始化。"}
    if RIGOL_DEVICE_INSTANCE.scope:
        return {"status": "connected", "ip": RIGOL_DEVICE_INSTANCE.ip, "message": "设备已连接"}
    else:
        return {"status": "disconnected", "message": "设备未连接"}


@app.post("/api/rigol/capture/start", tags=["示波器采集"], status_code=202)
def start_rigol_capture(request: RigolCaptureRequest):
    if not RIGOL_DEVICE_INSTANCE or not RIGOL_DEVICE_INSTANCE.scope:
        raise HTTPException(status_code=400, detail="设备未连接，请先调用 /api/rigol/connect 接口。")
    task_id = f"rigol_{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
    RIGOL_TASK_MANAGER[task_id] = {
        'status': 'pending',
        'message': '任务已创建，等待启动...',
        'start_time': datetime.now()
    }
    thread = threading.Thread(target=rigol_capture_worker, args=(task_id, request))
    thread.start()
    logger.info(f"已为 Rigol 采集启动后台任务，Task ID: {task_id}")
    return {"status": "accepted", "message": "采集任务已启动", "task_id": task_id}


@app.get("/api/rigol/capture/status/{task_id}", tags=["示波器采集"])
def get_rigol_capture_status(task_id: str):
    task = RIGOL_TASK_MANAGER.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="未找到指定的 Rigol 任务ID")
    return task


@app.post("/api/capture/start", tags=["采集控制"], status_code=202)
def start_capture_task(params: CaptureParams):
    task_id = f"task_{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
    TASK_MANAGER[task_id] = {
        'status': 'running', 'progress': 0, 'message': '任务已启动...',
        'stop_event': threading.Event(),
        'params': params.model_dump(),
        'start_time': datetime.now()
    }
    thread = threading.Thread(target=capture_worker, args=(task_id, params))
    thread.start()
    return {"status": "accepted", "message": "采集任务已启动", "task_id": task_id}


@app.get("/api/capture/status/{task_id}", tags=["采集控制"])
def get_task_status(task_id: str):
    task = TASK_MANAGER.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="未找到指定的任务ID")
    response_data = {
        key: value
        for key, value in task.items()
        if not isinstance(value, threading.Event)
    }
    return response_data


@app.post("/api/feature/extract", tags=["特征提取"], response_model=FeatureExtractResponse)
def extract_features(request: FeatureExtractRequest):
    try:
        file_path = request.file_path
        if not os.path.exists(file_path):
            raise HTTPException(status_code=404, detail=f"文件不存在: {file_path}")
        try:
            data = np.fromfile(file_path, dtype=np.float32)
            logger.info(f"成功读取文件: {file_path}, 数据长度: {len(data)}")
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"文件读取失败: {str(e)}")
        data_time = data[::2]
        if len(data_time) == 0:
            raise HTTPException(status_code=400, detail="提取时间序列数据失败，数据长度为0")
        if request.medium in ['电力线', 'VGA线']:
            data_time = data_time[:80000 * 12:12]
            logger.info(f"{request.medium}数据下采样后长度: {len(data_time)}")
        medium = request.medium
        win_size = request.win_size
        if win_size is None:
            medium_win_map = {
                '被复线': 64, '网线': 200, '串行通信线': 512, '电力线': 400, 'VGA线': 400
            }
            if medium not in medium_win_map:
                raise HTTPException(status_code=400,
                                    detail=f"不支持的介质类型: {medium}，支持的类型: {list(medium_win_map.keys())}")
            win_size = medium_win_map[medium]
        logger.info(f"使用窗口大小: {win_size}, 介质类型: {medium}")
        feature_array = data_feature(data_time, win_size)
        if len(feature_array) == 0:
            raise HTTPException(status_code=400,
                                detail=f"特征计算失败，窗口数量为0（数据长度: {len(data_time)}, 窗口大小: {win_size}）")
        return FeatureExtractResponse(
            status="success",
            message=f"特征提取成功（窗口数量: {len(feature_array)}）",
            file_path=file_path,
            medium=medium,
            win_size=win_size,
            data_length=len(data_time),
            feature_count=len(feature_array),
            features=feature_array.tolist()
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"特征提取失败: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"特征提取失败: {str(e)}")


@app.post("/api/feature/medium", tags=["特征提取"], response_model=MediumFeatureResponse)
def get_medium_features(request: FeatureExtractRequest):
    try:
        feature_response = extract_features(request)
        medium_feature_map = {
            '被复线': ['峰峰值', '裕度因子', '标准差'],
            '网线': ['峰峰值', '波形因子', '峰值因子'],
            '串行通信线': ['标准差', '均方根', '整流平均值'],
            '电力线': ['方根幅值', '峭度', '波形因子'],
            'VGA线': ['方根幅值', '峭度', '波形因子']
        }
        if request.medium not in medium_feature_map:
            raise HTTPException(status_code=400, detail=f"不支持的介质类型: {request.medium}")
        selected_feature_names = medium_feature_map[request.medium]
        all_feature_names = [
            '均值', '方差', '偏度', '峭度', '标准差', '均方根', '方根幅值',
            '整流平均值', '峰峰值', '波形因子', '峰值因子', '裕度因子', '脉冲因子'
        ]
        feature_indices = [all_feature_names.index(name) for name in selected_feature_names]
        selected_features = [
            [window_features[i] for i in feature_indices]
            for window_features in feature_response.features
        ]
        return MediumFeatureResponse(
            status="success",
            message=f"成功筛选出 {request.medium} 的特征",
            file_path=feature_response.file_path,
            medium=feature_response.medium,
            selected_features=selected_feature_names,
            feature_values=selected_features
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"介质特征筛选失败: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"介质特征筛选失败: {str(e)}")


@app.post("/api/grad_cam/analyze", tags=["Grad-CAM分析"], response_model=GradCAMResponse)
def analyze_grad_cam(request: GradCAMRequest):
    try:
        if request.modelType not in MODEL_PROCESSORS:
            raise HTTPException(
                status_code=400,
                detail=f"不支持的模型类型: {request.modelType}，支持类型: {list(MODEL_PROCESSORS.keys())}"
            )
        if not os.path.exists(request.filePath):
            raise HTTPException(status_code=404, detail=f"文件不存在: {request.filePath}")
        processor = MODEL_PROCESSORS[request.modelType]
        result_data_np = processor(request.filePath)
        if not all(key in result_data_np for key in ["input_signal", "original_signal", "cam_curve"]):
            raise HTTPException(status_code=500, detail=f"{request.modelType}模型返回格式异常")
        grad_cam_result = GradCAMResult(
            input_signal={"data": result_data_np["input_signal"].tolist(),
                          "length": len(result_data_np["input_signal"])},
            original_signal={"data": result_data_np["original_signal"].tolist(),
                             "length": len(result_data_np["original_signal"])},
            cam_curve={"data": result_data_np["cam_curve"].tolist(), "length": len(result_data_np["cam_curve"])}
        )
        return GradCAMResponse(
            status="success",
            message=f"{request.modelType}模型Grad-CAM分析完成",
            modelType=request.modelType,
            result=grad_cam_result,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Grad-CAM分析失败: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"处理失败: {str(e)}")


@app.post("/api/feature_extraction/extract", tags=["可解释特征提取"], response_model=FeatureExtractionResponse)
def feature_extraction(request: FeatureExtractionRequest):
    try:
        model = FEATURE_MODELS.get(request.modelType)
        if model is None:
            raise HTTPException(status_code=400, detail=f"不支持或未成功加载的模型类型: {request.modelType}")
        result_data = process_feature_extraction(request.filePath, model, request.modelType)
        extraction_result = FeatureExtractionResult(
            input_signal=SignalData(data=result_data["input_signal"].tolist(), length=len(result_data["input_signal"])),
            extracted_feature=SignalData(data=result_data["extracted_feature"].tolist(),
                                         length=len(result_data["extracted_feature"])),
            original_signal=SignalData(data=result_data["original_signal"].tolist(),
                                       length=len(result_data["original_signal"])),
            metrics=MetricsComparison(
                before=MetricsData(**result_data["metrics"]["before"]),
                after=MetricsData(**result_data["metrics"]["after"])
            )
        )
        print("特征处理接口已经处理完毕，准备返回数据")
        return FeatureExtractionResponse(
            message=f"{request.modelType}模型特征提取完成",
            modelType=request.modelType,
            result=extraction_result
        )
    except (FileNotFoundError, ValueError) as e:
        logger.warning(f"处理请求时发生已知错误: {str(e)}")
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"特征提取时发生未知错误: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"处理失败，发生内部错误: {str(e)}")


# --- [新] 第一层分类接口 (逻辑来自 predict_from_iq.py) ---
@app.post("/predict/cable_type_batch", response_model=List[Layer1ResponseItem], tags=["分类识别"])
async def predict_cable_type_batch(request: BatchRequest):
    """
    接收一个包含多个IQ文件路径的列表，并对每个文件进行电缆类型预测。
    使用最新的 PyTorch CNN 模型和统一的数据处理流程。
    """
    model = MODELS.get('layer1_cable_type')
    if model is None:
        raise HTTPException(status_code=503, detail="第一层分类模型未成功加载，服务当前不可用。")

    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    model.to(device)

    results = []
    for path in request.iq_file_paths:
        try:
            if not os.path.exists(path):
                raise FileNotFoundError(f"文件未找到: {path}")
            prediction_result = predict_single_file_with_cnn(model, path, device)
            results.append(Layer1ResponseItem(**prediction_result))
        except Exception as e:
            logger.error(f"处理文件 '{path}' 时发生错误: {e}", exc_info=True)
            results.append(
                Layer1ResponseItem(
                    file_path=path, total_slices=0, final_prediction="分析失败",
                    type_counts={}, error=str(e)
                )
            )
    return results


@app.post("/process_batch/serial", response_model=Layer2Response, tags=["分类识别"])
async def process_serial_batch(request: BatchRequest):
    serial_model = MODELS.get('layer2_serial')
    if serial_model is None:
        raise HTTPException(status_code=500, detail="串行线波特率识别模型未加载")
    logger.info(f"收到串行线批量处理请求，文件数: {len(request.iq_file_paths)}")
    try:
        svg_filepath = generate_serial_svg(request.iq_file_paths, serial_model, OUTPUT_DIR)
        if svg_filepath is None:
            raise HTTPException(status_code=400, detail="处理失败，没有生成任何结果图。")
        with open(svg_filepath, "rb") as f:
            svg_bytes = f.read()
        svg_base64_content = base64.b64encode(svg_bytes).decode("utf-8")
        logger.info(f"串行线处理完成，SVG已编码为Base64。")
        return Layer2Response(
            svg_content=svg_base64_content,
            message=f"成功处理 {len(request.iq_file_paths)} 个串行线样本。"
        )
    except Exception as e:
        logger.error(f"处理串行线样本时发生错误: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"处理串行线样本失败: {str(e)}")


# ###########################################################################
# ############## 以下为本次修改的核心区域 ####################################
# ###########################################################################

# --- [新] 网线排序的响应模型 ---
class NetworkRankResponse(BaseModel):
    """定义网线（基于内部排序）的输出结果"""
    file_path: str
    classification: str
    magnitude: float
    error: Optional[str] = None


# ###########################################################################
# ############## 以下为本次修改的核心区域 ####################################
# ###########################################################################

# 删除了之前版本的 NetworkRankResponse 模型，因为不再需要返回JSON列表。
# 该接口现在将复用已有的 Layer2Response 模型。

@app.post("/process_batch/network",
          response_model=Layer2Response,  # 关键修改：响应模型与串行、被复线接口保持一致
          tags=["分类识别"])
async def process_network_batch(request: BatchRequest):
    """
    [逻辑已更新以匹配Java后端]
    接收一个IQ文件路径列表，计算每个文件的中心幅值，
    生成一个展示排序结果的SVG条形图，并返回该图的Base64编码。
    """
    if not request.iq_file_paths:
        raise HTTPException(status_code=400, detail="请求的文件路径列表不能为空。")

    logger.info(f"收到网线批量处理请求，文件数: {len(request.iq_file_paths)}，将生成排序图。")
    try:
        # 直接调用已有的SVG生成函数，该函数内部包含了排序逻辑
        svg_filepath = generate_network_magnitude_svg(request.iq_file_paths, OUTPUT_DIR)

        if svg_filepath is None or not os.path.exists(svg_filepath):
            raise HTTPException(status_code=500, detail="处理失败，未能生成SVG结果图。")

        # 读取SVG文件内容并进行Base64编码
        with open(svg_filepath, "rb") as f:
            svg_bytes = f.read()
        svg_base64_content = base64.b64encode(svg_bytes).decode("utf-8")

        logger.info(f"网线排序图处理完成，SVG已编码为Base64。")

        # 返回与 Layer2ResultVO 兼容的格式
        return Layer2Response(
            svg_content=svg_base64_content,
            message=f"成功处理 {len(request.iq_file_paths)} 个网线样本并生成排序图。"
        )
    except Exception as e:
        logger.error(f"处理网线样本并生成SVG时发生错误: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"处理网线样本失败: {str(e)}")


# ###########################################################################
# ############## 以上为本次修改的核心区域 ####################################
# ###########################################################################
# ###########################################################################
# ############## 以上为本次修改的核心区域 ####################################
# ###########################################################################


@app.post("/process_batch/bfx", response_model=Layer2Response, tags=["分类识别"])
async def process_bfx_batch(request: BatchRequest):
    bfx_model = MODELS.get('layer2_bfx')
    if bfx_model is None:
        raise HTTPException(status_code=500, detail="被复线识别模型未加载")
    logger.info(f"收到被复线批量处理请求，文件数: {len(request.iq_file_paths)}")
    try:
        svg_filepath = generate_bfx_svg(request.iq_file_paths, bfx_model, OUTPUT_DIR)
        if svg_filepath is None:
            raise HTTPException(status_code=400, detail="处理失败，没有生成任何结果图。")
        with open(svg_filepath, "rb") as f:
            svg_bytes = f.read()
        svg_base64_content = base64.b64encode(svg_bytes).decode("utf-8")
        logger.info(f"被复线处理完成，SVG已编码为Base64。")
        return Layer2Response(
            svg_content=svg_base64_content,
            message=f"成功处理 {len(request.iq_file_paths)} 个被复线样本。"
        )
    except Exception as e:
        logger.error(f"处理被复线样本时发生错误: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"处理被复线样本失败: {str(e)}")


@app.post("/predict/vga", response_model=Layer2Response, tags=["分类识别"])
async def process_vga_batch(request: BatchRequest):
    logger.info(f"收到VGA批量处理请求，文件数: {len(request.iq_file_paths)}")
    placeholder_svg = """
    <svg width="400" height="300" xmlns="http://www.w3.org/2000/svg">
        <rect width="100%" height="100%" fill="#f0f0f0"/>
        <text x="200" y="150" text-anchor="middle" font-family="Arial" font-size="16" fill="#666">VGA信号分析功能</text>
        <text x="200" y="180" text-anchor="middle" font-family="Arial" font-size="14" fill="#666">即将推出，敬请期待</text>
    </svg>
    """
    svg_base64_content = base64.b64encode(placeholder_svg.encode("utf-8")).decode("utf-8")
    return Layer2Response(
        svg_content=svg_base64_content,
        message=f"VGA分析功能开发中，已处理 {len(request.iq_file_paths)} 个样本的占位响应。"
    )


class KGRequest(BaseModel):
    source_name: str


class KGAnswer(BaseModel):
    explain: str


class KGSourceList(BaseModel):
    sources: List[str]


@app.get("/kg/sources", response_model=KGSourceList, tags=["知识图谱接口"])
async def get_sources():
    if not KG_driver:
        raise HTTPException(status_code=503, detail="知识图谱服务不可用")
    try:
        sources = KG_driver.get_all_leakage_sources()
        return KGSourceList(sources=sources)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取泄漏源列表失败: {str(e)}")


@app.post("/kg/file_KGAnalyze", response_model=KGAnswer, tags=["知识图谱接口"])
async def file_KGanalyze(request: KGRequest):
    if not KG_driver:
        raise HTTPException(status_code=503, detail="知识图谱服务不可用")
    try:
        result = KG_driver.KGAnalyze(request.source_name)
        return KGAnswer(explain=result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"使用知识图谱分析信号失败: {str(e)}")


@app.post("/kg/text_KGAnalyze", response_model=KGAnswer, tags=["知识图谱接口"])
async def text_KGanalyze(request: KGRequest):
    if not KG_driver:
        raise HTTPException(status_code=503, detail="知识图谱服务不可用")
    try:
        if not request.source_name:
            raise HTTPException(status_code=400, detail=f"请输入文本！")
        words = jieba.lcut(request.source_name)
        unique_words = set(words)
        matched_words = [word for word in unique_words if word in KG_driver.dict_set]
        if matched_words:
            result_parts = []
            for name in matched_words:
                analysis = KG_driver.KGAnalyze2(name)
                explanation = KG_driver.find_explain(name)
                result_parts.append(f"{analysis}\n{explanation}")
            final_result = "\n----------------------------------------------------\n".join(result_parts)
            return KGAnswer(explain=final_result)
        return KGAnswer(explain="抱歉，知识图谱中暂未更新此内容")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"使用知识图谱分析文本失败: {str(e)}")


@app.get("/api/test-mysql", tags=["数据库测试"])
async def test_mysql_connection():
    """测试MySQL数据库连接并查询样本信息"""
    try:
        # 先测试连接
        connection = get_mysql_connection()
        connection.close()

        # 查询前10条记录作为测试
        samples = query_iq_samples_from_db(limit=10)

        return {
            "status": "success",
            "message": f"数据库连接成功，查询到 {len(samples)} 条记录",
            "mysql_available": MYSQL_AVAILABLE,
            "sample_count": len(samples),
            "samples": samples
        }

    except Exception as e:
        return {
            "status": "error",
            "message": f"数据库连接或查询失败: {str(e)}",
            "mysql_available": MYSQL_AVAILABLE,
            "sample_count": 0,
            "samples": []
        }


@app.get("/", tags=["基础API"])
async def root():
    """根路径，返回API信息"""
    return {
        "message": "IQ信号处理和可视化API",
        "mysql_available": MYSQL_AVAILABLE,
        "endpoints": {
            "visualization": "/svg/network_magnitude",
            "mysql_test": "/api/test-mysql"
        }
    }


if __name__ == "__main__":
    # 测试百分比计算逻辑和新的分组可视化
    print("=== 百分比分布测试 ===")
    test_percentage_calculation()

    print("\n=== 分类效果图表可视化测试 ===")
    test_grouped_chart_visualization()

    print("\n=== 启动服务器 ===")

    TASK_MANAGER.clear()
    RIGOL_TASK_MANAGER.clear()
    logger.info("服务器启动，所有任务管理器已清空。")
    logger.info("新功能: 简化分类图表，按传入IQ文件顺序分组显示（100%/80%/60%/40%/20%等级）")
    logger.info("显示特点: 去除横轴和装饰，使用完整文件名，仅保留核心分类信息")
    uvicorn.run(app, host="localhost", port=5000)