import { existsSync } from 'node:fs'
import { defineConfig } from '@playwright/test'

const port = process.env.NIDUS_TEST_PORT ?? '5173'
const baseURL = 'http://127.0.0.1:' + port
const chrome = 'C:/Program Files/Google/Chrome/Application/chrome.exe'
export default defineConfig({
  testDir: 'tests', workers: 1, timeout: 45000,
  use: { baseURL, viewport: { width: 1440, height: 900 },
    launchOptions: existsSync(chrome) ? { executablePath: chrome } : {} },
  webServer: process.env.NIDUS_TEST_EXTERNAL === '1' ? undefined : { command: 'node node_modules/vite/bin/vite.js --strictPort --port ' + port, url: baseURL, reuseExistingServer: false },
})