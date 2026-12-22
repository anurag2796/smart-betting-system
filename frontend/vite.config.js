import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (!id.includes('node_modules')) return undefined
          if (id.includes('recharts') || id.includes('d3-')) return 'vendor-charts'
          if (id.includes('lucide-react')) return 'vendor-icons'
          if (id.includes('react-dom') || id.includes('/react/')) return 'vendor-react'
          if (id.includes('socket.io')) return 'vendor-realtime'
          return 'vendor-misc'
        },
      },
    },
  },
  server: {
    proxy: {
      '/stats': 'http://127.0.0.1:8000',
      '/models': 'http://127.0.0.1:8000',
      '/analytics': 'http://127.0.0.1:8000',
      '/wallet': 'http://127.0.0.1:8000',
      '/bets': 'http://127.0.0.1:8000',
      '/matches': 'http://127.0.0.1:8000',
      '/live-odds': 'http://127.0.0.1:8000',
      '/train': 'http://127.0.0.1:8000',
      '/health': 'http://127.0.0.1:8000',
      '/passbook': 'http://127.0.0.1:8000',
      '/betting': 'http://127.0.0.1:8000',
      '/api': 'http://127.0.0.1:8000',
      '/socket.io': { target: 'http://127.0.0.1:8000', ws: true },
    }
  }
})
