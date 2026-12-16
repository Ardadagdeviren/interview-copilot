import react from '@vitejs/plugin-react'
import { defineConfig } from 'electron-vite'

export default defineConfig({
  main: {},
  preload: {},
  // Backend yalnızca bu adresi kabul eder; port doluysa sessizce başka porta geçme.
  renderer: { plugins: [react()], server: { port: 5173, strictPort: true } },
})
