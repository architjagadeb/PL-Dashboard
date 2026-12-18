/// <reference types="vitest/config" />
import path from 'node:path'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Local only (BR-11): the dev server binds to localhost, and /api is proxied to the API on 127.0.0.1:8000.
// The proxy sends Host 127.0.0.1:<port>, which the API's loopback Host check accepts. API_PORT overrides 8000.
const apiPort = process.env.API_PORT ?? '8000'
export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@': path.resolve(import.meta.dirname, './src') } },
  server: {
    host: 'localhost',
    port: 5173,
    strictPort: true,
    proxy: { '/api': { target: `http://127.0.0.1:${apiPort}`, changeOrigin: true } },
  },
  preview: { host: 'localhost', port: 4173, strictPort: true },
  test: { globals: true, environment: 'jsdom', setupFiles: ['./src/test/setup.ts'], css: false },
})
