/// <reference types="vitest/config" />
import { fileURLToPath } from 'node:url'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, searchForWorkspaceRoot } from 'vite'

const srcDir = fileURLToPath(new URL('./src', import.meta.url))
const i18nDir = fileURLToPath(new URL('../i18n', import.meta.url))

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@': srcDir } },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
  },
  server: {
    cors: false,
    // Le catalogue de textes vit à la racine du dépôt, hors de app/.
    fs: { allow: [searchForWorkspaceRoot(process.cwd()), i18nDir] },
    // En dev, l'API est servie par uvicorn derrière ce proxy : jamais de CORS.
    proxy: {
      '/api': { target: 'http://127.0.0.1:8000', changeOrigin: false },
    },
  },
})
