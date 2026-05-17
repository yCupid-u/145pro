import { App } from 'vue'
import { createRouter, createWebHistory, RouteRecordRaw } from 'vue-router'
import remainingRouter from './modules/remaining'
// ==================== 1. 导入您新建的路由模块 ====================
import electricRouter from './modules/electric'

// 在 ruoyi-vue-pro 中，业务路由（如 electricRouter）通常是动态添加的。
// 这里为了演示方便，我们将其作为静态路由（constantRoutes）直接加载。
// 在您的实际项目中，您应该将它从这里移除，并通过权限逻辑（通常在 permission.ts 中）动态 addRoute。
export const constantRoutes: RouteRecordRaw[] = [
  ...remainingRouter,
  ...electricRouter // <-- 将其添加到路由数组
]

// 创建路由实例
const router = createRouter({
  history: createWebHistory(import.meta.env.VITE_BASE_PATH),
  strict: true,
  routes: constantRoutes, // <-- 使用包含您模块的路由配置
  scrollBehavior: () => ({ left: 0, top: 0 })
})

export const resetRouter = (): void => {
  const resetWhiteNameList = ['Redirect', 'Login', 'NoFind', 'Root']
  router.getRoutes().forEach((route) => {
    const { name } = route
    if (name && !resetWhiteNameList.includes(name as string)) {
      router.hasRoute(name) && router.removeRoute(name)
    }
  })
}

export const setupRouter = (app: App<Element>) => {
  app.use(router)
}

export default router
