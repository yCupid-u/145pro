/**
 * @description 电子模块的路由配置
 * @参考文档 http://doc.iocoder.cn/vue-pro/route-and-nav/
 */
import type { RouteRecordRaw } from 'vue-router' // 导入 TypeScript 类型
import { getParentLayout } from '@/utils/routerHelper'

// [!重要] 请务必确认此路径是否正确，这是您项目的基础布局组件。
// 标准路径通常是 '@/layout/index.vue'。
const Layout = () => import('@/layout/Layout.vue')

const electricRouter: RouteRecordRaw[] = [
  {
    path: '/electric',
    component: Layout,
    redirect: '/electric/home',
    name: 'Electric',
    meta: {
      title: '电子模块',
      icon: 'carbon:chip'
    },
    children: [
      {
        path: 'home',
        name: 'ElectricHome',
        component: () => import('@/views/Home/Index.vue'),
        meta: {
          title: '功能主页',
          affix: true
        }
      },
      {
        // 【已更新】功能一：智能识别
        path: 'analysis',
        // 请确保组件 'src/views/electric/analysis/index.vue' 的 name 与这里一致
        name: 'IntelligentRecognition', 
        component: () => import('@/views/electric/analysis/index.vue'),
        meta: {
          title: '智能识别'
        }
      },
      {
        // 【已更新】功能二：信息抽取
        path: 'analysis/layer2',
        // 请确保组件 'src/views/electric/analysis/layer2/index.vue' 的 name 为 'Layer2Analysis'
        name: 'Layer2Analysis',
        component: () => import('@/views/electric/analysis/layer2/index.vue'),
        meta: {
          title: '信息抽取'
        }
      },
      {
        // 【新增】功能三：特征提取
        path: 'feature-extraction',
        // 请确保组件 'src/views/denoising/csvrecords/DENOISE/Analysis.vue' 的 name 与这里一致
        name: 'FeatureExtraction',
        component: () => import('@/views/denoising/csvrecords/DENOISE/Analysis.vue'),
        meta: {
          title: '特征提取'
        }
      },
      {
        // 【新增】功能四：特征可视化
        path: 'feature-visualization',
        // 请确保组件 'src/views/electric/feature/index.vue' 的 name 与这里一致
        name: 'FeatureVisualization',
        component: () => import('@/views/electric/feature/index.vue'),
        meta: {
          title: '特征可视化'
        }
      }
    ]
  }
]

export default electricRouter

