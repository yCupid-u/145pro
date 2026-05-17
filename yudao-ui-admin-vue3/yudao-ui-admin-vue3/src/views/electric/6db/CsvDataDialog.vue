<script setup lang="ts">
import { ref, onMounted } from 'vue';

// --- 响应式状态 ---
const dialogVisible = ref(false);
const tableData = ref<any[]>([]); // 存储解析后的表格数据
const isLoading = ref(true); // 控制加载状态
const errorMessage = ref(''); // 存储错误信息

/**
 * @description 使用原生 JavaScript 解析 CSV 字符串
 * @param csvText - 从文件读取的原始 CSV 文本
 * @returns 解析后的对象数组
 */
function parseCsv(csvText: string): any[] {
  // 使用正则表达式 /\r?\n/ 来分割行，以兼容 Windows (\r\n) 和 Unix (\n) 的换行符
  const lines = csvText.trim().split(/\r?\n/);
  if (lines.length < 2) {
    return []; // 如果没有数据行，返回空数组
  }

  // 1. 提取表头并处理空列名
  const headers = lines[0].split(',').map(header => {
    return header.trim() === '' ? 'Unnamed: 0' : header.trim();
  });

  // 2. 解析数据行
  const data = [];
  for (let i = 1; i < lines.length; i++) {
    const values = lines[i].split(',');
    if (values.length !== headers.length) {
      console.warn(`跳过格式错误的CSV行 ${i + 1}:`, lines[i]);
      continue;
    }

    const entry: { [key: string]: any } = {};
    for (let j = 0; j < headers.length; j++) {
      const key = headers[j];
      let value: any = values[j]?.trim() || '';
      
      if (!isNaN(value as any) && value !== '') {
        value = Number(value);
      }
      
      entry[key] = value;
    }
    data.push(entry);
  }
  return data;
}


/**
 * @description 异步加载并解析 public 文件夹下的 CSV 文件
 */
const loadCsvData = async () => {
  try {
    isLoading.value = true;
    errorMessage.value = '';
    const response = await fetch('/output1.csv'); 
    if (!response.ok) {
      throw new Error(`无法加载文件 '/output1.csv': ${response.status} ${response.statusText}。请确保文件名正确并且文件已放置在 public 文件夹下。`);
    }

    // 【关键修复】
    // 1. 先将返回结果作为二进制的 ArrayBuffer 读取
    const buffer = await response.arrayBuffer();
    // 2. 使用 TextDecoder 并指定 'gbk' 编码来解码中文
    const decoder = new TextDecoder('gbk');
    const csvText = decoder.decode(buffer);

    const parsedData = parseCsv(csvText);
    
    if (parsedData.length === 0 && csvText.length > 0) {
      throw new Error('CSV 文件解析后没有数据，请检查文件格式是否正确。');
    }

    tableData.value = parsedData.slice(0, 500);

  } catch (error: any) {
    console.error('加载CSV数据失败:', error);
    errorMessage.value = error.message || '加载或解析CSV文件时发生未知错误。';
  } finally {
    isLoading.value = false;
  }
};

// --- 生命周期钩子 ---
onMounted(() => {
  loadCsvData();
});

// --- 方法 ---
const open = () => {
  dialogVisible.value = true;
};

defineExpose({
  open,
});
</script>

<template>
  <el-dialog
    v-model="dialogVisible"
    title="信噪比SNR分析"
    width="80%"
    top="5vh"
    :draggable="true"
    :close-on-click-modal="false"
  >
    <!-- 加载状态 -->
    <div v-if="isLoading" v-loading="true" class="loading-container" element-loading-text="正在加载数据..."></div>

    <!-- 错误状态 -->
    <el-alert v-else-if="errorMessage" :title="errorMessage" type="error" show-icon :closable="false" />

    <!-- 成功状态：显示表格 -->
    <div v-else class="table-container">
      <div class="header-container">
        <el-alert
          title="本次分析500条数据，计算得出电磁环境平均信噪比：-4.72dB"
          type="success"
          :closable="false"
        />
      </div>
      <el-table :data="tableData" border stripe class="data-table" height="100%">
        <!-- <el-table-column prop="Unnamed: 0" label="序号" width="80" /> -->
        <el-table-column prop="电磁泄漏信号文件名" label="电磁泄漏信号文件名" min-width="250" sortable />
        <el-table-column prop="电磁背景信号文件名" label="电磁背景信号文件名" min-width="250" sortable />
        <el-table-column prop="信息信号功率(mW)" label="信息信号功率(mW)" min-width="180" sortable />
        <el-table-column prop="噪声信号功率(mW)" label="噪声信号功率(mW)" min-width="180" sortable />
        <el-table-column prop="信噪比(dB)"  label="信噪比(dB)" :formatter="(row,column,cellValue)=> Number(cellValue).toFixed(2)" min-width="150" sortable />
      </el-table>
    </div>

    <template #footer>
      <span class="dialog-footer">
        <el-button type="primary" @click="dialogVisible = false">关闭</el-button>
      </span>
    </template>
  </el-dialog>
</template>

<style scoped>
.table-container, .loading-container {
  height: calc(85vh - 100px);
  display: flex;
  flex-direction: column;
}
.loading-container {
  display: flex;
  justify-content: center;
  align-items: center;
}
.header-container {
  display: flex;
  justify-content: flex-end;
  margin-bottom: 10px;
}
.data-table {
  flex-grow: 1;
}
</style>
```

这次更新后，代码会先以二进制方式安全地读取文件，然后用正确的 `gbk` 编码进行“翻译”，这样中文列名就能被正确识别，表格数据也就能完整地显示出