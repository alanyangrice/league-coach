import path from 'node:path'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The built page goes into the Python package, so running the coach needs no Node.js.
// During development (`npm run dev`), API and clip requests go to the Python server on :8765.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@': path.resolve(__dirname, './src') } },
  build: { outDir: '../leaguecoach/webui', emptyOutDir: true },
  server: {
    proxy: { '/api': 'http://127.0.0.1:8765', '/clips': 'http://127.0.0.1:8765' },
  },
})
