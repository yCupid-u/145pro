<template>
  <div class="app-container">
    <!-- 顶部卡片：IQ样本选择 -->
    <el-card class="box-card" shadow="never">
      <template #header>
        <div class="card-header">
          <span class="title">IQ样本数据库</span>
          <span class="subtitle">请选择一个样本文件以计算其特征</span>
        </div>
      </template>

      <!-- 新增：搜索工作栏 -->
      <ContentWrap>
    <!-- 搜索工作栏 -->
    <el-form
      class="-mb-15px"
      :model="queryParams"
      ref="queryFormRef"
      :inline="true"
      label-width="88px"
    >
      <el-form-item label="IQ样本名" prop="fileName">
        <el-input
          v-model="queryParams.fileName"
          placeholder="请输入IQ样本名"
          clearable
          @keyup.enter="handleQuery"
          class="!w-240px"
        />
      </el-form-item>
      <el-form-item label="传输介质" prop="medium">
        <el-select
          v-model="queryParams.medium"
          placeholder="请选择传输介质"
          clearable
          class="!w-240px"
          @change="handleMediumChange"
        >
          <el-option
            v-for="dict in filteredMediumDict"
            :key="dict.value"
            :label="dict.label"
            :value="dict.value"
          />
        </el-select>
      </el-form-item>
      <el-form-item label="信号类型" prop="signalType">
        <el-select
          v-model="queryParams.signalType"
          placeholder="请选择信号类型"
          clearable
          class="!w-240px"
          @change="handleSignalTypeChange"
        >
          <el-option
            v-for="dict in filteredSignalTypeDict"
            :key="dict.value"
            :label="dict.label"
            :value="dict.value"
          />
        </el-select>
      </el-form-item>
      <el-form-item label="采样时间" prop="createTime">
        <el-date-picker
          v-model="queryParams.createTime"
          value-format="YYYY-MM-DD HH:mm:ss"
          type="daterange"
          start-placeholder="开始日期"
          end-placeholder="结束日期"
          :default-time="[new Date('1 00:00:00'), new Date('1 23:59:59')]"
          class="!w-220px"
        />
      </el-form-item>
      
      <!-- 新增的信号注入搜索条件 -->
      <el-form-item label="信号注入" prop="signalInject">
        <el-select v-model="queryParams.signalInject" placeholder="请选择是否注入信号" class="!w-240px" clearable>
          <el-option label="无" value="无" />
          <el-option label="注入电磁背景信号" value="注入电磁背景信号" />
        </el-select>
      </el-form-item>

      <el-form-item>
        <el-button @click="handleQuery"><Icon icon="ep:search" class="mr-5px" /> 搜索</el-button>
        <el-button @click="resetQuery"><Icon icon="ep:refresh" class="mr-5px" /> 重置</el-button>
      </el-form-item>
    </el-form>
  </ContentWrap>
</el-card>

      <!-- 列表 -->
      <el-table
        v-loading="loadingList"
        :data="list"
        height="500px"
        highlight-current-row
       
      >
     <el-table-column label="IQ样本ID" align="center" prop="id" />
      <el-table-column label="IQ样本名" align="center" prop="fileName" />
      <el-table-column label="传输介质" align="center" prop="medium" />
      <!-- <el-table-column label="信号类型" align="center" prop="signalType" /> -->
      <!-- <el-table-column label="信号特有字段" align="center" prop="signalSpecialType" /> -->
      <el-table-column label="中心频率(Hz)" align="center" prop="centerFrequency" />
      <el-table-column label="带宽(Hz)" align="center" prop="bandwidth" />
     
      <el-table-column label="信号注入" align="center" prop="signalInject"/>

      <el-table-column label="操作" align="center" min-width="180px"> 
          <template #default="scope" >
            <el-button
              link
              type="primary"
              @click="handleCalculate(scope.row, 'all')"
              :loading="loadingCalculate.all && selectedSampleId === scope.row.id"
            >
              计算全部特征
            </el-button>
            <el-button
              link
              type="success"
              @click="handleCalculate(scope.row, 'key')"
              :loading="loadingCalculate.key && selectedSampleId === scope.row.id"
            >
              计算关键特征
            </el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-pagination
        class="pagination-container"
        v-model:current-page="queryParams.pageNo"
        v-model:page-size="queryParams.pageSize"
        :page-sizes="[5, 10, 20, 50]"
        layout="total, sizes, prev, pager, next, jumper"
        :total="total"
        @size-change="getList"
        @current-change="getList"
      />
    

    <!-- 底部卡片：特征图绘制 -->
    <el-card class="box-card mt-4" shadow="never">
      <template #header>
        <div class="card-header">
          <span class="title">特征曲线图</span>
        </div>
      </template>

      <div v-if="loadingCalculate.all || loadingCalculate.key" class="result-placeholder">
        <div class="loading-indicator">
          <el-icon class="is-loading" size="32"><Loading /></el-icon>
          <span class="loading-text">正在请求特征计算，请稍候...</span>
        </div>
      </div>

      <div v-else-if="allFeatureNames.length > 0" class="results-wrapper">
        <!-- 关键特征提示信息 -->
        <div v-if="keyFeatureInfo" class="key-feature-info">
          <el-alert 
            :title="keyFeatureInfo" 
            type="success" 
            :closable="false"
            show-icon
            effect="dark"
            class="feature-alert"
          >
            <template #title>
              <div class="alert-title-wrapper">
                <el-icon class="feature-icon"><StarFilled /></el-icon>
                <span class="alert-title-text">{{ keyFeatureInfo }}</span>
              </div>
            </template>
          </el-alert>
        </div>
        
        <!-- 关键特征表格模块 -->
        <!-- <div v-if="keyFeatureInfo" class="key-feature-table-section">
          <el-card class="key-feature-card" shadow="always">
            <template #header>
              <div class="feature-header">
                <el-icon class="feature-icon"><Star /></el-icon>
                <span class="feature-title">关键特征分析报告</span>
                <el-tag type="success" size="small">{{ currentMediumType }}</el-tag>
              </div>
            </template>
            
            <div class="feature-description">
              <p class="description-text">{{ keyFeatureInfo }}</p>
            </div>
            
            <el-table 
              :data="keyFeatureTableData" 
              stripe 
              border
              class="key-feature-table"
              :header-cell-style="{ background: '#f5f7fa', color: '#606266', fontWeight: 'bold' }"
            >
              <el-table-column label="序号" type="index" width="80" align="center" />
              <el-table-column label="关键特征名称" prop="name" min-width="150" align="center">
                <template #default="scope">
                  <el-tag type="primary" effect="dark">{{ scope.row.name }}</el-tag>
                </template>
              </el-table-column>
              <el-table-column label="特征描述" prop="description" min-width="200" />
              <el-table-column label="应用场景" prop="application" min-width="180" />
              <el-table-column label="重要性" prop="importance" width="100" align="center">
                <template #default="scope">
                  <el-rate 
                    v-model="scope.row.importance" 
                    disabled 
                    show-score 
                    text-color="#ff9900"
                    score-template="{value}星"
                  />
                </template>
              </el-table-column>
            </el-table>
          </el-card>
        </div> -->
        
        <div class="controls-bar">
          <el-select
            v-model="selectedFeatureNames"
            multiple
            collapse-tags
            collapse-tags-tooltip
            placeholder="请选择要显示的特征图"
            class="feature-select"
          >
            <el-option
              v-for="name in allFeatureNames"
              :key="name"
              :label="name"
              :value="name"
            />
          </el-select>
          <el-button-group class="ml-4">
            <el-button type="primary" plain @click="selectAllCharts">全选</el-button>
            <el-button type="danger" plain @click="clearSelection">清空</el-button>
          </el-button-group>
        </div>

        <div class="charts-grid">
          <div
            v-for="name in selectedFeatureNames"
            :key="name"
            :ref="setChartRef"
            class="chart-container"
          ></div>
        </div>
        <div v-if="selectedFeatureNames.length === 0" class="no-chart-selected">
          <el-empty description="请从上方选择至少一个特征图进行显示" />
        </div>
      </div>

      <div v-else class="result-placeholder">
        <el-empty description="请从上方列表选择一个样本进行特征计算" />
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, reactive, watch, onBeforeUnmount, nextTick, computed } from 'vue';
import { ElMessage, ElEmpty } from 'element-plus';
import type { FormInstance } from 'element-plus';
import { Loading, StarFilled } from '@element-plus/icons-vue';
import * as echarts from 'echarts';
import type { ECharts } from 'echarts';
import { getDictOptions, DictDataType } from '@/utils/dict'

import { IqSampleApi ,IqSampleVO} from '@/api/electric/iqSample';
import { calculateAllFeatures, calculateKeyFeatures } from '@/api/electric/feature';

defineOptions({ name: 'FeatureAnalysis' });

// --- 状态定义 ---
const loadingList = ref(true);
const loadingCalculate = reactive({ all: false, key: false });
const list = ref<IqSampleVO[]>([])
const total = ref(0);
const queryFormRef = ref<FormInstance>();
const selectedSampleId = ref<number | null>(null);

// 字典数据
const mediumDict = ref<DictDataType[]>(getDictOptions('medium_type'))
const signalTypeDict = ref<DictDataType[]>(getDictOptions('electric_type'))

// 传输介质和信号类型的预设配置
const mediumPresets = {
  '串行通信线': {
    centerFrequency: 350000,
    bandwidth: 500000,
    sampleRate: 3.125e6,
    referenceLevel: -20,
    signalType: '指令控制报文'
  },
  '网线': {
    centerFrequency: 10000000,
    bandwidth: 5000000,
    sampleRate: 30.72e6,
    referenceLevel: -10,
    signalType: '数据报文信号'
  },
  '被复线': {
    centerFrequency: 20000000,
    bandwidth: 40000000,
    sampleRate: 50e6,
    referenceLevel: -10,
    signalType: '数据报文信号'
  },
  '视频线缆': {
    centerFrequency: 150e6,
    bandwidth: 20e6,
    sampleRate: 50e6,
    referenceLevel: -30,
    signalType: '视频图传信号'
  },
  '视频线缆': {
    centerFrequency: 150e6,
    bandwidth: 20e6,
    sampleRate: 50e6,
    referenceLevel: -30,
    signalType: '视频图传信号'
  }
}

// 将分页和搜索参数合并
const queryParams = reactive({
  pageNo: 1,
  pageSize: 5,
  fileName: undefined as string | undefined,
  medium: undefined as string | undefined,
  signalType: undefined as string | undefined,
  createTime: []
});

const chartInstances = new Map<HTMLElement, ECharts>();
const featuresData = ref<Record<string, number[]> | null>(null);
const chartElements = ref<HTMLElement[]>([]);

const allFeatureNames = ref<string[]>([]);
const selectedFeatureNames = ref<string[]>([]);
const keyFeatureInfo = ref<string>(''); // 关键特征说明信息
const currentMediumType = ref<string>(''); // 当前传输介质类型
const keyFeatureTableData = ref<any[]>([]); // 关键特征表格数据

// 计算属性：根据选择的信号类型过滤传输介质
const filteredMediumDict = computed(() => {
  if (!queryParams.signalType) {
    return mediumDict.value
  }
  
  const selectedSignalType = signalTypeDict.value.find(dict => dict.value === queryParams.signalType)
  if (!selectedSignalType) {
    return mediumDict.value
  }
  
  // 找到对应的传输介质
  const availableMediums: string[] = []
  Object.entries(mediumPresets).forEach(([mediumName, config]) => {
    if (config.signalType === selectedSignalType.label) {
      availableMediums.push(mediumName)
    }
  })
  
  return mediumDict.value.filter(dict => availableMediums.includes(dict.label))
})

// 计算属性：根据选择的传输介质过滤信号类型
const filteredSignalTypeDict = computed(() => {
  if (!queryParams.medium) {
    return signalTypeDict.value
  }
  
  const selectedMedium = mediumDict.value.find(dict => dict.value === queryParams.medium)
  if (!selectedMedium) {
    return signalTypeDict.value
  }
  
  const config = mediumPresets[selectedMedium.label]
  if (!config) {
    return signalTypeDict.value
  }
  
  // 只返回对应的信号类型
  return signalTypeDict.value.filter(dict => dict.label === config.signalType)
})

const setChartRef = (el: any) => {
  if (el) chartElements.value.push(el);
};

// --- API 调用与数据处理 ---

/** 查询列表 */
const getList = async () => {
  loadingList.value = true;
  try {
    const data = await IqSampleApi.getIqSamplePage(queryParams);
    list.value = data.list;
    total.value = data.total;
  } catch (error) {
    console.error('获取样本列表失败:', error);
    ElMessage.error('获取样本列表失败');
  } finally {
    loadingList.value = false;
  }
};

/** 搜索按钮操作 */
const handleQuery = () => {
  queryParams.pageNo = 1;
  getList();
};

/** 重置按钮操作 */
const resetQuery = () => {
  queryFormRef.value?.resetFields();
  handleQuery();
};

/** 传输介质变化处理 */
const handleMediumChange = (selectedValue: string) => {
  if (!selectedValue) {
    queryParams.signalType = undefined
    return
  }
  
  const selectedOption = mediumDict.value.find(dict => dict.value === selectedValue)
  const presetKey = selectedOption ? selectedOption.label : ''
  const config = mediumPresets[presetKey]

  if (config) {
    const signalTypePreset = signalTypeDict.value.find(dict => dict.label === config.signalType)
    queryParams.signalType = signalTypePreset ? String(signalTypePreset.value) : undefined
  } else {
    queryParams.signalType = undefined
  }
}

/** 信号类型变化处理 */
const handleSignalTypeChange = (selectedValue: string) => {
  if (!selectedValue) {
    queryParams.medium = undefined
    return
  }
  
  const selectedSignalType = signalTypeDict.value.find(dict => dict.value === selectedValue)
  if (!selectedSignalType) {
    queryParams.medium = undefined
    return
  }
  
  // 查找对应的传输介质
  const matchingMedium = Object.entries(mediumPresets).find(([_, config]) => {
    return config.signalType === selectedSignalType.label
  })
  
  if (matchingMedium) {
    const [mediumName] = matchingMedium
    const mediumOption = mediumDict.value.find(dict => dict.label === mediumName)
    
    if (mediumOption) {
      queryParams.medium = String(mediumOption.value)
    } else {
      // 尝试模糊匹配或者查找相似的名称
      const similarMedium = mediumDict.value.find(dict => 
        dict.label.includes('vga') || 
        dict.label.includes('VGA') || 
        dict.label.includes('视频') ||
        dict.label.includes('图传')
      )
      if (similarMedium) {
        queryParams.medium = String(similarMedium.value)
      }
    }
  } else {
    // 如果没有找到匹配的传输介质，清空
    queryParams.medium = undefined
  }
}

const handleCalculate = async (row: any, type: 'all' | 'key') => {
  selectedSampleId.value = row.id;
  loadingCalculate[type] = true;

  // 清理旧图表数据
  featuresData.value = null;
  allFeatureNames.value = [];
  selectedFeatureNames.value = [];
  keyFeatureInfo.value = '';
  currentMediumType.value = '';
  chartInstances.forEach(chart => chart.dispose());
  chartInstances.clear();
  chartElements.value = [];

  try {
    const apiToCall = type === 'all' ? calculateAllFeatures : calculateKeyFeatures;
    const result = await apiToCall(row.id);

    if (!result || !result.features || Object.keys(result.features).length === 0) {
      ElMessage.warning('特征数据为空，无法生成图表。');
      return;
    }

    featuresData.value = result.features;
    allFeatureNames.value = Object.keys(result.features);
    selectedFeatureNames.value = [...allFeatureNames.value]; // 默认全选

    // 生成关键特征说明信息
    if (type === 'key') {
      const mediumLabel = mediumDict.value.find(dict => dict.value === row.medium)?.label || '';
      currentMediumType.value = mediumLabel;
      
      // 使用后端返回的实际特征名称
      const actualFeatureNames = Object.keys(result.features);
      const keyFeatures = actualFeatureNames.map(name => ({
        name: name,
        description: '实际计算得出的特征',
        application: '信号特性分析',
        importance: 5
      }));
      
      keyFeatureTableData.value = keyFeatures;
      keyFeatureInfo.value = `针对 "${mediumLabel}" 传输介质，本次计算的${actualFeatureNames.length}个关键特征分别是：${actualFeatureNames.join('、')}。这些特征能够有效反映该传输介质的信号特性。`;
    }

  } catch (error: any) {
    const message = error.msg || `特征计算失败`;
    ElMessage.error(message);
  } finally {
    loadingCalculate[type] = false;
    selectedSampleId.value = null;
  }
};

// --- 图表渲染与控制 ---
const selectAllCharts = () => { selectedFeatureNames.value = [...allFeatureNames.value]; };
const clearSelection = () => { selectedFeatureNames.value = []; };

// 监听选择的特征变化，重新渲染图表
watch(selectedFeatureNames, async () => {
  chartInstances.forEach(chart => chart.dispose());
  chartInstances.clear();
  chartElements.value = [];
  await nextTick(); // 等待DOM更新
  renderCharts();
}, { deep: true });

// 渲染 ECharts 图表
const renderCharts = () => {
  if (chartElements.value.length > 0 && featuresData.value && chartElements.value.length === selectedFeatureNames.value.length) {
    chartElements.value.forEach((chartDom, index) => {
      const name = selectedFeatureNames.value[index];
      const data = featuresData.value![name];
      if (!data) return;

      // 使用科学计数法格式化函数
      const yAxisFormatter = (value: number) => {
        if (value === 0) return '0';
        return value.toExponential(2);
      };

      const myChart = echarts.init(chartDom, 'light', { renderer: 'svg' });
      const option = {
        title: { text: name, left: 'center', textStyle: { fontSize: 15 } },
        tooltip: { 
          trigger: 'axis',
          formatter: (params: any) => {
            const dataIndex = params[0].dataIndex;
            const value = data[dataIndex];
            return `特征点: ${dataIndex + 1}<br/>数值: ${value.toExponential(6)}`;
          }
        },
        grid: { 
          left: '15%', 
          right: '8%', 
          bottom: '15%', 
          top: '15%',
          containLabel: true,
          borderColor: '#ddd',
          show: true,
          borderWidth: 1
        },
        xAxis: { 
          type: 'category', 
          name: '特征点序号', 
          nameLocation: 'middle',
          nameGap: 30,
          data: Array.from({ length: data.length }, (_, i) => i + 1),
          axisLabel: {
            formatter: (value: string) => `P${value}`,
            rotate: 0,
            margin: 10
          }
        },
        yAxis: { 
          type: 'value', 
          name: '特征值', 
          nameLocation: 'middle', 
          nameGap: 60,
          nameRotate: 90,
          axisLabel: {
            formatter: yAxisFormatter,
            margin: 10
          }
        },
        series: [{ 
          name: name, 
          type: 'line', 
          smooth: true, 
          showSymbol: false, 
          data: data,
          lineStyle: { width: 2 },
          itemStyle: { color: '#409EFF' }
        }],
        dataZoom: [{ type: 'inside' }, { type: 'slider' }],
      };
      myChart.setOption(option);
      chartInstances.set(chartDom, myChart);
    });
  }
};

// 监听图表容器元素列表的变化
watch(() => chartElements.value.length, (newLength) => {
  if (newLength > 0 && newLength === selectedFeatureNames.value.length) {
    renderCharts();
  }
});

const resizeCharts = () => chartInstances.forEach(chart => chart.resize());

// --- 生命周期钩子 ---
onMounted(() => {
  getList();
  window.addEventListener('resize', resizeCharts);
});

onBeforeUnmount(() => {
  chartInstances.forEach(chart => chart.dispose());
  window.removeEventListener('resize', resizeCharts);
});
</script>

<style scoped>
/* 您的样式代码非常棒，无需修改，这里保持原样 */
.app-container {
  --app-bg-color: #f4f7fa;
  --card-bg-color: #ffffff;
  --border-color: #e4e7ed;
  --text-color-primary: #303133;
  --text-color-regular: #606266;
  --text-color-secondary: #909399;
  background-color: var(--app-bg-color);
  padding: 24px;
}
.box-card {
  border: 1px solid var(--border-color);
  border-radius: 12px;
}
.card-header {
  display: flex;
  align-items: center;
  gap: 12px;
}
.card-header .title {
  font-size: 18px;
  font-weight: 600;
}
.card-header .subtitle {
  font-size: 14px;
  color: var(--text-color-secondary);
}
:deep(.el-card__body) {
  padding: 20px;
}
/* 新增：为搜索表单添加底部边距 */
.search-form {
  padding-bottom: 15px;
  border-bottom: 1px solid var(--border-color);
  margin-bottom: 20px;
}
.pagination-container {
  margin-top: 20px;
  padding-top: 20px;
  border-top: 1px solid var(--border-color);
  display: flex;
  justify-content: flex-end;
}
.result-placeholder {
  padding: 40px 0;
  display: flex;
  justify-content: center;
  align-items: center;
  color: var(--text-color-secondary);
  font-size: 16px;
  min-height: 300px;
}
.loading-indicator {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 16px;
}
.loading-text {
  font-size: 16px;
}
.key-feature-info {
  margin-bottom: 25px;
  animation: slideInDown 0.8s ease-out;
}

.key-feature-info :deep(.el-alert) {
  border-radius: 12px;
  border: 2px solid #67c23a;
  box-shadow: 0 4px 20px rgba(103, 194, 58, 0.3);
  background: linear-gradient(135deg, #67c23a 0%, #85ce61 100%);
  position: relative;
  overflow: hidden;
}

.key-feature-info :deep(.el-alert)::before {
  content: '';
  position: absolute;
  top: 0;
  left: -100%;
  width: 100%;
  height: 100%;
  background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.4), transparent);
  animation: shimmer 2s infinite;
}

.key-feature-info :deep(.el-alert__content) {
  font-size: 16px;
  font-weight: 600;
  line-height: 1.6;
  color: white;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.2);
}

.alert-title-wrapper {
  display: flex;
  align-items: center;
  gap: 10px;
}

.feature-icon {
  font-size: 20px;
  color: #ffd700;
  animation: pulse 1.5s ease-in-out infinite alternate;
}

.alert-title-text {
  flex: 1;
  font-size: 16px;
  font-weight: 600;
}

@keyframes slideInDown {
  from {
    opacity: 0;
    transform: translateY(-30px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes shimmer {
  0% {
    left: -100%;
  }
  100% {
    left: 100%;
  }
}

@keyframes pulse {
  from {
    transform: scale(1);
  }
  to {
    transform: scale(1.2);
  }
}
.controls-bar {
  padding-bottom: 20px;
  display: flex;
  align-items: center;
}
.feature-select {
  width: 450px;
}
.charts-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(380px, 1fr));
  gap: 20px;
}
.chart-container {
  width: 100%;
  min-height: 320px;
  border-radius: 10px;
  border: 2px solid #e4e7ed;
  padding: 16px;
  box-sizing: border-box;
  background-color: #fcfcfc;
  transition: all 0.3s ease;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.05);
}
.chart-container:hover {
  transform: translateY(-4px);
  box-shadow: 0 6px 16px rgba(0, 0, 0, 0.12);
  border-color: #409EFF;
}
.no-chart-selected {
  min-height: 200px;
}
.mt-4 {
  margin-top: 24px;
}
.ml-4 {
  margin-left: 16px;
}
</style>
