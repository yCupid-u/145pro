<script setup lang="ts">
import { ref, reactive, defineEmits, defineExpose } from 'vue';
import { ElMessage, type FormInstance } from 'element-plus';
import { Search, Refresh } from '@element-plus/icons-vue';
import { getIqSamplePage } from '@/api/electric/6db';
import type { IqSampleRespVO, IqSamplePageReqVO } from '@/api/electric/6db';
import { getDictOptions, DictData } from '@/utils/dict';
import { formatDate } from '@/utils/formatTime';

// --- Component Definition ---
const emit = defineEmits(['selected']);

// --- Reactive State ---
const dialogVisible = ref(false);
const loading = ref(true);
const total = ref(0);
const sampleList = ref<IqSampleRespVO[]>([]);
const queryFormRef = ref<FormInstance>();

const queryParams = reactive<IqSamplePageReqVO>({
  pageNo: 1,
  pageSize: 10,
  fileName: '',
  medium: undefined,
  signalType: undefined,
  signalSpecialType: undefined,
  signalInject: undefined, // 新增：信号注入字段
  createTime: undefined,
});

// --- Dictionaries ---
const mediumDict = ref<DictData[]>(getDictOptions('medium_type'));
const signalTypeDict = ref<DictData[]>(getDictOptions('electric_type'));

// --- Core Logic ---

/**
 * Opens the dialog and fetches the initial list of samples.
 */
const open = () => {
  dialogVisible.value = true;
  getList();
};

/**
 * Fetches the list of IQ samples from the API based on the current query parameters.
 */
async function getList() {
  loading.value = true;
  try {
    const data = await getIqSamplePage(queryParams);
    sampleList.value = data.list;
    total.value = data.total;
  } catch (error) {
    ElMessage.error('加载样本列表失败');
    console.error('API Error in getIqSamplePage:', error);
  } finally {
    loading.value = false;
  }
}

/**
 * Handles the search button click. Resets to the first page and fetches the list.
 */
function handleQuery() {
  queryParams.pageNo = 1;
  getList();
}

/**
 * Resets the query form to its default state and fetches the list.
 */
function resetQuery() {
  queryFormRef.value?.resetFields();
  handleQuery();
}

/**
 * Handles the selection of a sample. Emits the 'selected' event to the parent
 * and closes the dialog.
 * @param {IqSampleRespVO} sample The selected sample object.
 */
function handleSelectSample(sample: IqSampleRespVO) {
  emit('selected', sample);
  dialogVisible.value = false;
}

// --- Expose Methods ---
// Exposes the 'open' method to be called from the parent component.
defineExpose({
  open,
});
</script>

<template>
  <el-dialog v-model="dialogVisible" title="选择样本" width="70%" append-to-body>
    <!-- Search Form -->
    <el-form
      class="-mb-15px"
      :model="queryParams"
      ref="queryFormRef"
      :inline="true"
      label-width="88px"
    >
      <el-form-item label="文件名" prop="fileName">
        <el-input
          v-model="queryParams.fileName"
          placeholder="请输入文件名"
          clearable
          @keyup.enter="handleQuery"
          class="!w-240px"
        />
      </el-form-item>
      
      <!-- 【新】增加信号特殊字段搜索框 -->
      <el-form-item label="特殊字段" prop="signalSpecialType">
        <el-input
          v-model="queryParams.signalSpecialType"
          placeholder="请输入信号特殊字段"
          clearable
          @keyup.enter="handleQuery"
          class="!w-240px"
        />
      </el-form-item>

      <!-- 新增的信号注入搜索条件 -->
      <el-form-item label="信号注入" prop="signalInject">
        <el-select 
          v-model="queryParams.signalInject" 
          placeholder="请选择是否注入信号" 
          class="!w-240px" 
          clearable
        >
          <el-option label="无" value="无" />
          <el-option label="注入电磁背景信号" value="注入电磁背景信号" />
        </el-select>
      </el-form-item>

      <el-form-item label="传输介质" prop="medium">
        <el-select
          v-model="queryParams.medium"
          placeholder="请选择传输介质"
          clearable
          class="!w-240px"
        >
          <el-option
            v-for="dict in mediumDict"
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
        >
          <el-option
            v-for="dict in signalTypeDict"
            :key="dict.value"
            :label="dict.label"
            :value="dict.value"
          />
        </el-select>
      </el-form-item>
      <el-form-item label="采集时间" prop="createTime">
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
      <el-form-item>
        <el-button @click="handleQuery"><el-icon class="mr-5px"><Search /></el-icon> 搜索</el-button>
        <el-button @click="resetQuery"><el-icon class="mr-5px"><Refresh /></el-icon> 重置</el-button>
      </el-form-item>
    </el-form>

    <!-- Data Table -->
    <el-table v-loading="loading" :data="sampleList" class="mt-20px">
     <el-table-column label="IQ样本ID" align="center" prop="id" />
      <el-table-column label="IQ样本名" align="center" prop="fileName" />
      
      <!-- 【新】增加信号特殊字段列 -->
      <!-- <el-table-column label="信号特有字段" align="center" prop="signalSpecialType" /> -->

      <el-table-column label="传输介质" align="center" prop="medium">
        <template #default="scope">
          <span>{{ mediumDict.find(d => d.value === scope.row.medium)?.label }}</span>
        </template>
      </el-table-column>
      <!-- <el-table-column label="信号类型" align="center" prop="signalType"> -->
        <!-- <template #default="scope">
          <span>{{ signalTypeDict.find(d => d.value === scope.row.signalType)?.label }}</span>
        </template>
      </el-table-column> -->
      <el-table-column label="采集时间" align="center" prop="createTime" width="180">
        <template #default="scope">
          <span>{{ formatDate(scope.row.createTime) }}</span>
        </template>
      </el-table-column>
      <el-table-column label="操作" align="center">
        <template #default="scope">
          <el-button link type="primary" @click="handleSelectSample(scope.row)">
            选择
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- Pagination -->
    <el-pagination
      class="mt-20px"
      :total="total"
      v-model:current-page="queryParams.pageNo"
      v-model:page-size="queryParams.pageSize"
      layout="total, sizes, prev, pager, next, jumper"
      @size-change="getList"
      @current-change="getList"
    />
  </el-dialog>
</template>
