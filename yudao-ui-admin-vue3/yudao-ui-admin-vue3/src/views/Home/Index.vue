<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import BackgroundImage from '@/views/Home/background.png'

// 【重要】为了让页面缓存(keep-alive)生效，组件的 name 必须和路由配置中的 name 属性完全一致。
// 我们在路由中定义为 'ElectricHome'，所以这里也要是 'ElectricHome'。
defineOptions({ name: 'ElectricHome' })

const router = useRouter()

// 【已修改】更新了按钮的 path，使其与路由配置 `router/modules/electric.ts` 完全对应。
// router.push() 需要使用完整的访问路径。
const buttons = ref([
  { label: '智能识别', path: '/electric/analysis' }, // 功能一
  { label: '信息抽取', path: '/electric/analysis/layer2' }, // 功能二
  { label: '特征提取', path: '/electric/feature-extraction' }, // 功能三
  { label: '特征可视化', path: '/electric/feature-visualization' }// 功能四
  // { label: '功能五', path: '/path-for-page5' } // 占位符
])

function navigateTo(path) {
  if (path && path.startsWith('/path-for-')) {
    console.warn('此按钮为占位符，未定义导航路径')
  } else if (path) {
    router.push(path)
  } else {
    console.warn('此按钮未定义导航路径')
  }
}
</script>

<template>
  <div
    class="relative w-full h-screen bg-cover bg-center flex flex-col items-center justify-end text-white"
    :style="{ backgroundImage: 'url(' + BackgroundImage + ')' }"
  >
    <!-- 遮罩层 -->
    <div class="absolute inset-0 bg-black opacity-30"></div>
    <!-- 内容容器 -->
    <div class="relative z-10 text-center pb-32">
      <!-- 按钮组 -->
      <div class="space-x-4">
        <button
          v-for="button in buttons"
          :key="button.label"
          @click="navigateTo(button.path)"
          class="px-10 py-4 bg-white bg-opacity-20 backdrop-blur-sm border border-white border-opacity-30 rounded-lg text-lg font-bold shadow-lg transition-all duration-300 hover:bg-opacity-30 hover:scale-105 transform"
        >
          {{ button.label }}
        </button>
      </div>
    </div>
  </div>
</template>

<style>
/* 样式保持不变 */
body {
  margin: 0;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
}
</style>

