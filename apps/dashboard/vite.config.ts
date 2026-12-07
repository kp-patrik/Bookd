import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'
import { resolve } from 'node:path'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  resolve: {
    dedupe: ['react', 'react-dom'],
    alias: {
      react: resolve(__dirname, 'node_modules/react'),
      'react-dom': resolve(__dirname, 'node_modules/react-dom'),
      '@bookd/design-tokens': resolve(__dirname, '../../packages/design-tokens/src'),
      '@bookd/shared-i18n': resolve(__dirname, '../../packages/shared-i18n/src'),
    },
  },
})
