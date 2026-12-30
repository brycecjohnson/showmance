/// <reference types="vitest/config" />
import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig(({ command, mode }) => {
  const env = loadEnv(mode, process.cwd(), 'VITE_')
  // Without an API address the app runs on made-up restaurants. That must be
  // asked for, or a broken deploy would look like a working one.
  if (command === 'build' && !env.VITE_API_URL && env.VITE_MOCK_API !== 'true') {
    throw new Error('Set VITE_API_URL to the API address, or use "npm run build:demo".')
  }

  return {
    plugins: [react()],
    test: {
      globals: true,
      environment: 'jsdom',
      setupFiles: ['./src/test/setup.ts'],
      css: false,
    },
  }
})
