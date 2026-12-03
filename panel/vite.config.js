import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Derlenen dosyaları FastAPI /panel altında sunar (app/main.py). Geliştirmede API istekleri 8000'e gider.
export default defineConfig({
  base: '/panel/',
  plugins: [react()],
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
})
