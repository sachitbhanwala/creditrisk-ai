import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (/node_modules\/(react|react-dom|react-is|scheduler)\//.test(id)) return 'react-vendor'
          if (/node_modules\/(recharts|victory-vendor|d3-[^/]+|lodash|decimal.js-light)\//.test(id)) return 'charts'
        },
      },
    },
  },
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': { target: process.env.CREDITRISK_BACKEND || 'http://127.0.0.1:8000' },
      '/health': { target: process.env.CREDITRISK_BACKEND || 'http://127.0.0.1:8000' },
    },
  },
})
