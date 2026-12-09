import { createReadStream, statSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import type { Connect, Plugin } from 'vite'
import { defineConfig } from 'vite'

const pathname = '/reference/Machine_Learning_Essentials.pdf'
const original = fileURLToPath(new URL('../backend/data/Machine_Learning_Essentials.pdf', import.meta.url))

const servePdf: Connect.NextHandleFunction = (req, res, next) => {
  if (req.url?.split('?')[0] !== pathname || !['GET', 'HEAD'].includes(req.method ?? '')) return next()
  try {
    const size = statSync(original).size
    res.setHeader('Content-Type', 'application/pdf')
    res.setHeader('Content-Length', size)
    res.setHeader('X-Content-Type-Options', 'nosniff')
    if (req.method === 'HEAD') return res.end()
    const stream = createReadStream(original)
    stream.on('error', () => res.destroy())
    stream.pipe(res)
  } catch {
    res.statusCode = 404
    res.end('Reference book unavailable.')
  }
}

const reference: Plugin = {
  name: 'local-reference-book',
  configureServer(server) { server.middlewares.use(servePdf) },
  configurePreviewServer(server) { server.middlewares.use(servePdf) },
}

const target = process.env.NIDUS_BACKEND_URL ?? 'http://127.0.0.1:8000'
const proxy = {
  '^/ui/history(?:/|$|\\?)': { target, timeout: 45000, proxyTimeout: 45000 },
  '^/ui/ask(?:$|\\?)': { target, timeout: 45000, proxyTimeout: 45000 },
  '^/ui/book-visual(?:$|\\?)': { target },
  '^/ask(?:$|\\?)': { target, timeout: 45000, proxyTimeout: 45000 },
  '^/health(?:$|\\?)': { target },
}

export default defineConfig({
  plugins: [reference],
  server: { host: '127.0.0.1', proxy },
  preview: { host: '127.0.0.1', proxy },
})
