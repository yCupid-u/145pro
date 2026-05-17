#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
网线样本分类效果演示脚本
按传入顺序展示分组分类效果

新功能特点:
1. 保持传入IQ文件的原始顺序
2. 按顺序分配到5个百分比等级（100%、80%、60%、40%、20%）
3. 每个等级使用不同颜色主题
4. 展示分类效果而非性能排序
5. 包含位置统计信息面板和图例
"""

import numpy as np
import matplotlib.pyplot as plt
import matplotlib
from datetime import datetime
import io
import os

# 设置中文字体
plt.rcParams['font.sans-serif'] = ['SimHei', 'DejaVu Sans', 'Arial Unicode MS']
plt.rcParams['axes.unicode_minus'] = False
plt.rcParams['font.size'] = 10
plt.rcParams['savefig.dpi'] = 300
plt.rcParams['figure.dpi'] = 100

def create_demo_classification_chart():
    """创建演示用的分类效果条形图"""
    
    # 模拟测试数据 - 10个网线样本（按传入顺序，不按性能排序）
    sample_data = [
        {"name": "sample_001.iq", "magnitude": -52.1},
        {"name": "sample_002.iq", "magnitude": -41.8},
        {"name": "sample_003.iq", "magnitude": -66.2},
        {"name": "sample_004.iq", "magnitude": -38.7},
        {"name": "sample_005.iq", "magnitude": -71.3},
        {"name": "sample_006.iq", "magnitude": -44.6},
        {"name": "sample_007.iq", "magnitude": -57.2},
        {"name": "sample_008.iq", "magnitude": -60.8},
        {"name": "sample_009.iq", "magnitude": -43.4},
        {"name": "sample_010.iq", "magnitude": -56.7},
    ]
    
    # 保持传入顺序，不进行排序
    ordered_results = sample_data
    total_samples = len(ordered_results)
    
    print(f"演示数据 - 按传入顺序展示分类效果:")
    for i, res in enumerate(ordered_results):
        print(f"  {i+1:2d}. {res['name']} -> {res['magnitude']:.2f}dB")
    
    # 按百分比等级分组数据 - 按传入顺序分配等级
    groups = {
        '100%': [], '80%': [], '60%': [], '40%': [], '20%': []
    }
    
    # 将数据按传入顺序分配到等级组中
    for i, res in enumerate(ordered_results):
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
        if len(file_name) > 18:
            display_name = f"{file_name[:8]}...{file_name[-7:]}"
        else:
            display_name = file_name
            
        groups[group_key].append({
            'name': display_name,
            'value': res['magnitude'],
            'pos_pct': pos_pct,
            'order': i + 1,
            'original_name': file_name
        })

    # 创建图形
    values = [res['magnitude'] for res in ordered_results]
    height = max(10, total_samples * 0.6 + 5 * 1.5)
    width = 20
    
    fig, ax = plt.subplots(figsize=(width, height))
    
    # 定义每个等级的颜色
    colors = {
        '100%': '#FF6B6B',  # 红色 - 第一组（传入顺序前20%）
        '80%': '#4ECDC4',   # 青绿色 - 第二组
        '60%': '#45B7D1',   # 蓝色 - 第三组
        '40%': '#96CEB4',   # 浅绿色 - 第四组
        '20%': '#FFEAA7'    # 黄色 - 第五组（传入顺序后20%）
    }

    y_pos = 0
    group_positions = []
    
    # 绘制分组条形图
    for group_name in ['100%', '80%', '60%', '40%', '20%']:
        group_data = groups[group_name]
        if not group_data:
            continue
            
        group_start_y = y_pos
        
        # 绘制组标题背景
        if len(group_data) > 0:
            ax.axhspan(y_pos - 0.3, y_pos + len(group_data) - 0.7, 
                      facecolor=colors[group_name], alpha=0.1, zorder=0)
        
        # 绘制该组的条形图
        for i, item in enumerate(group_data):
            bar_color = colors[group_name]
            
            bar = ax.barh(y_pos, item['value'], height=0.6, 
                         color=bar_color, alpha=0.8, 
                         edgecolor='white', linewidth=1)
            
            # 添加数据标签 - 显示文件名、传入顺序和位置分类
            label_text = f"{item['name']} (序号#{item['order']} - {item['pos_pct']})"
            x_pos = item['value'] + max(abs(item['value']) * 0.02, 0.1)
            
            ax.text(x_pos, y_pos, label_text,
                   va='center', ha='left', fontsize=9,
                   bbox=dict(boxstyle="round,pad=0.3", 
                            facecolor="white", alpha=0.9, 
                            edgecolor=bar_color, linewidth=1))
            
            y_pos += 1
        
        # 记录组位置
        if len(group_data) > 0:
            group_mid_y = group_start_y + (len(group_data) - 1) / 2
            group_positions.append((group_mid_y, group_name, len(group_data)))
            y_pos += 0.8  # 组间距

    # 设置坐标轴
    ax.set_ylim(-0.5, y_pos - 0.3)
    ax.set_xlabel('中心幅值 (dB)', fontsize=14, fontweight='bold')
    ax.set_ylabel('分类等级分组', fontsize=14, fontweight='bold')
    ax.set_title(f'网线样本分类效果演示 - 按传入顺序分组 (共{total_samples}个样本)', 
                fontsize=16, fontweight='bold', pad=20)
    
    # 隐藏Y轴刻度
    ax.set_yticks([])
    
    # 添加组标签
    for group_y, group_name, count in group_positions:
        ax.text(-max(values) * 0.15, group_y, 
               f'{group_name}\n等级\n({count}个)', 
               ha='center', va='center', fontsize=12, fontweight='bold',
               bbox=dict(boxstyle="round,pad=0.5", 
                        facecolor=colors[group_name], alpha=0.3,
                        edgecolor=colors[group_name], linewidth=2))
    
    # 添加网格线
    ax.grid(axis='x', linestyle='--', alpha=0.3, linewidth=0.5)
    ax.set_axisbelow(True)
    
    # 设置坐标轴样式
    ax.tick_params(axis='x', labelsize=11)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['left'].set_visible(False)
    
    # 添加统计信息面板
    stats_text = []
    stats_text.append(f"总样本数: {total_samples}")
    stats_text.append("分类分布 (按传入顺序):")
    
    for level in ['100%', '80%', '60%', '40%', '20%']:
        count = len(groups[level])
        if count > 0:
            # 计算该等级对应的传入位置范围
            if level == '100%':
                pos_range = "前20%位置"
            elif level == '80%':
                pos_range = "21%-40%位置"
            elif level == '60%':
                pos_range = "41%-60%位置"
            elif level == '40%':
                pos_range = "61%-80%位置"
            else:  # 20%
                pos_range = "后20%位置"
            stats_text.append(f"  {level}: {count}个 ({pos_range})")
    
    # 在图的右上角添加统计信息
    stats_box = '\n'.join(stats_text)
    ax.text(0.98, 0.98, stats_box, transform=ax.transAxes,
            verticalalignment='top', horizontalalignment='right',
            bbox=dict(boxstyle="round,pad=0.5", facecolor="lightgray", alpha=0.8),
            fontsize=10, fontfamily='monospace')
    
    # 添加颜色图例
    legend_elements = []
    for level in ['100%', '80%', '60%', '40%', '20%']:
        if len(groups[level]) > 0:
            from matplotlib.patches import Patch
            legend_elements.append(Patch(facecolor=colors[level], 
                                       label=f'{level}等级 ({len(groups[level])}个)'))
    
    if legend_elements:
        ax.legend(handles=legend_elements, loc='upper left', 
                 frameon=True, fancybox=True, shadow=True, fontsize=10)

    # 调整布局
    plt.subplots_adjust(left=0.25, right=0.95, top=0.92, bottom=0.08)
    plt.tight_layout(pad=3.0)
    
    # 保存图片
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f"demo_classification_chart_{timestamp}.png"
    plt.savefig(filename, dpi=300, bbox_inches='tight', 
                facecolor='white', edgecolor='none')
    
    print(f"\n演示图表已保存: {filename}")
    print("\n=== 分类统计 (按传入顺序) ===")
    for level in ['100%', '80%', '60%', '40%', '20%']:
        count = len(groups[level])
        if count > 0:
            print(f"{level}等级: {count}个样本")
            for item in groups[level]:
                print(f"  - {item['original_name']} (传入序号#{item['order']}, {item['pos_pct']})")
    
    plt.show()

if __name__ == "__main__":
    print("=== 网线样本分类效果演示 ===")
    print("按传入顺序展示分组分类效果（不按性能排序）...")
    create_demo_classification_chart()
