import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

const apiTarget=process.env.API_PROXY_TARGET || 'http://127.0.0.1:8000'

// 开发时前端跑 5173，/api 与 /files 代理到 FastAPI(8000)
export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    proxy: {
      '/api': { target: apiTarget, changeOrigin: true },
      '/files': { target: apiTarget, changeOrigin: true },
    },
  },
})
