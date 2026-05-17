def generate_network_magnitude_svg_fixed(iq_file_paths: List[str], output_dir: str) -> Optional[str]:
    """
    [更新函数] 按传入IQ文件顺序展示分类效果的条形图SVG生成器。
    该函数计算每个IQ文件的中心幅值，保持原始顺序并按百分比等级分组展示分类效果。
    重点显示ID和signal_special_type两个关键字段。
    """
    results = []
    logger.info(f"开始处理 {len(iq_file_paths)} 个网线样本以计算中心幅值...")
    for path in iq_file_paths:
        try:
            mag = process_single_iq_file_net(path)
            
            # 查询数据库中对应的信号特征信息
            db_record = get_iq_sample_by_path(path)
            signal_features = format_signal_features(db_record)
            
            results.append({
                "name": Path(path).name, 
                "magnitude": mag,
                "signal_features": signal_features,
                "db_record": db_record,
                "full_path": path
            })
            logger.info(f"文件: {Path(path).name}, 中心幅值: {mag:.2f}, 特征: {signal_features}")
        except Exception as e:
            logger.error(f"处理文件 {path} 时出错: {e}")
            results.append({
                "name": Path(path).name, 
                "magnitude": -999,
                "signal_features": "处理错误",
                "db_record": None,
                "full_path": path
            })  # 记录错误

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
        # 获取信号特征信息
        signal_features = res.get('signal_features', '无特征信息')
            
        groups[group_key].append({
            'name': display_name,
            'value': res['magnitude'],
            'pos_pct': pos_pct,
            'order': i + 1,
            'original_name': file_name,
            'signal_features': signal_features,
            'db_record': res.get('db_record', None)
        })
        
        # 记录分类信息，包含信号特征
        logger.info(f"文件序号{i+1}: {file_name} -> {res['magnitude']:.2f}dB 分类等级:{group_key} 位置:{pos_pct} 特征:{signal_features}")

    # 使用 Matplotlib 绘制简化的分组图
    plt.rcParams['font.sans-serif'] = ['SimHei', 'DejaVu Sans', 'Arial Unicode MS']
    plt.rcParams['axes.unicode_minus'] = False
    plt.rcParams['font.size'] = 12
    plt.rcParams['savefig.dpi'] = 300
    plt.rcParams['figure.dpi'] = 100

    # 计算总的文件数量，考虑信号特征显示需要额外空间
    total_bars = sum(len(group) for group in groups.values() if len(group) > 0)
    
    # 计算最长文件名，动态调整图形宽度
    max_filename_len = 0
    for group_data in groups.values():
        for item in group_data:
            max_filename_len = max(max_filename_len, len(item['original_name']))
    
    # 根据最长文件名动态调整图形尺寸
    height = max(10, total_bars * 1.4 + 2)  # 增加高度以容纳特征信息
    width = max(14, min(24, max_filename_len * 0.12 + 10))  # 根据文件名长度调整宽度
    
    fig, ax = plt.subplots(figsize=(width, height))
    
    # 简化的颜色方案
    colors = {
        '100%': '#FF4444',  # 红色
        '80%': '#44CCAA',   # 青色
        '60%': '#4488DD',   # 蓝色
        '40%': '#88CC44',   # 绿色
        '20%': '#FFCC44'    # 黄色
    }

    y_pos = 0
    
    # 绘制简化的分组列表
    for group_name in ['100%', '80%', '60%', '40%', '20%']:
        group_data = groups[group_name]
        if not group_data:
            continue
        
        # 绘制组标题
        ax.text(-0.5, y_pos + len(group_data)/2 - 0.5, group_name, 
               ha='center', va='center', fontsize=16, fontweight='bold',
               bbox=dict(boxstyle="round,pad=0.3", facecolor=colors[group_name], alpha=0.8))
        
        # 绘制该组的文件名列表和关键信号字段（ID和signal_special_type）
        for i, item in enumerate(group_data):
            # 显示文件名
            file_text = f"{item['original_name']}"
            ax.text(0, y_pos, file_text, 
                   va='center', ha='left', fontsize=12, fontweight='bold')
            
            # 直接从db_record中提取ID和signal_special_type字段
            db_record = item.get('db_record')
            if db_record:
                # 提取并显示ID
                sample_id = db_record.get('id', '未知')
                ax.text(0, y_pos - 0.35, f"🆔 ID: {sample_id}", 
                       va='center', ha='left', fontsize=11, 
                       color='#1976D2', fontweight='bold')  # 蓝色，加粗
                
                # 提取并显示signal_special_type
                special_type = db_record.get('signal_special_type', '未知')
                ax.text(0, y_pos - 0.65, f"🔧 专用类型: {special_type}", 
                       va='center', ha='left', fontsize=11, 
                       color='#388E3C', fontweight='bold')  # 绿色，加粗
                
                y_pos += 1.4  # 为两个字段留出足够空间
            else:
                # 如果没有数据库记录，显示提示信息
                ax.text(0, y_pos - 0.35, f"🆔 ID: 无数据库记录", 
                       va='center', ha='left', fontsize=10, 
                       color='#F57C00', style='italic')  # 橙色，斜体
                ax.text(0, y_pos - 0.65, f"🔧 专用类型: 无数据库记录", 
                       va='center', ha='left', fontsize=10, 
                       color='#F57C00', style='italic')  # 橙色，斜体
                y_pos += 1.4
        
        y_pos += 0.5  # 组间距

    # 简化的坐标轴设置
    ax.set_xlim(-1, max(12, max_filename_len * 0.1 + 4))
    ax.set_ylim(-0.5, y_pos)
    ax.set_title(f'网线样本分类结果 (共{total_samples}个样本)', 
                fontsize=16, fontweight='bold', pad=20)
    
    # 隐藏所有坐标轴和刻度
    ax.set_xticks([])
    ax.set_yticks([])
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['bottom'].set_visible(False)
    ax.spines['left'].set_visible(False)
    
    # 反转Y轴，让100%在顶部
    ax.invert_yaxis()

    plt.tight_layout()

    # 将图像保存到内存中的SVG
    svg_buffer = io.BytesIO()
    plt.savefig(svg_buffer, format='svg', dpi=300, bbox_inches='tight', 
                facecolor='white', edgecolor='none', transparent=False,
                metadata={'Creator': 'Network Analysis Tool'})
    plt.close(fig)  # 关闭图形，释放内存

    svg_buffer.seek(0)

    # 读取SVG内容并进行优化
    svg_content = svg_buffer.getvalue().decode('utf-8')

    # 生成唯一的文件名
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    svg_filename = f"network_magnitude_{timestamp}.svg"
    svg_filepath = os.path.join(output_dir, svg_filename)

    # 确保输出目录存在
    os.makedirs(output_dir, exist_ok=True)

    # 保存SVG文件
    with open(svg_filepath, 'w', encoding='utf-8') as f:
        f.write(svg_content)

    logger.info(f"SVG图表已保存到: {svg_filepath}")
    return svg_filepath
