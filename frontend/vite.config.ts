import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// In development and preview, /api is forwarded to the backend, so no CORS is needed.
const proxy = { '/api': process.env.API_PROXY_TARGET ?? 'http://localhost:8000' }

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: { port: 5173, proxy },
  preview: { port: 4173, proxy },
})
