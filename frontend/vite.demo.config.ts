import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const backendPort = process.env.HANOI_BACKEND_PORT ?? '8002'
const frontendPort = Number(process.env.HANOI_FRONTEND_PORT ?? '5177')

export default defineConfig({
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    port: frontendPort,
    strictPort: true,
    proxy: {
      '/api': {
        target: `http://127.0.0.1:${backendPort}`,
        changeOrigin: true,
      },
    },
  },
})
