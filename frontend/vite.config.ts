import { fileURLToPath, URL } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// https://vite.dev/config/
export default defineConfig({
  plugins: [vue()],
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          vue: ['vue', 'vue-router', 'pinia'],
          element: ['element-plus'],
          elementIcons: ['@element-plus/icons-vue'],
          echartsCore: ['echarts/core'],
          echartsCharts: ['echarts/charts'],
          echartsComponents: ['echarts/components'],
          echartsRenderers: ['echarts/renderers'],
          markdown: ['marked'],
          http: ['axios'],
        },
      },
      onwarn(warning, warn) {
        if (
          warning.code === 'INVALID_ANNOTATION'
          && warning.id?.includes('node_modules/@vueuse/core')
        ) {
          return
        }
        warn(warning)
      },
    },
  },
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    port: 5173,
    proxy: {
      // 开发期把 /api 代理到后端，避免跨域
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
})
