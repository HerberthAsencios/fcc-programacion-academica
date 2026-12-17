import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    // Los montajes de Windows en Docker no siempre notifican cambios de archivos.
    watch: {
      usePolling: true,
      interval: 500,
    },
    proxy: {
      '/api': {
        target: 'http://backend:8000',
        changeOrigin: false,
      },
    },
  },
})
