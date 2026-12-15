import { defineConfig } from 'vitest/config'
import vue from '@vitejs/plugin-vue'

const proxy = {
  '/api': process.env.PAPERMIND_API_PROXY ?? 'http://127.0.0.1:8000',
}

export default defineConfig({
  plugins: [vue()],
  test: { server: { deps: { inline: [/element-plus/] } } },
  server: { host: '127.0.0.1', port: 5173, strictPort: true, proxy },
  preview: { host: '127.0.0.1', port: 4173, strictPort: true, proxy },
})
