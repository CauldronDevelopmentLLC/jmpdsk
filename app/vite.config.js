import {defineConfig} from 'vite'
import vue from '@vitejs/plugin-vue'

// Dev: everything but the app's own files goes to the jmpdesk server
const target = process.env.JMPDESK_SERVER || 'http://localhost:8253'

export default defineConfig({
  plugins: [vue()],
  server: {
    proxy: {'^/(?!@|src/|node_modules/|index\\.html|$)': {
      target, changeOrigin: true,
      // The server's /_remote/* only takes requests from its own origin
      configure: proxy => proxy.on('proxyReq', req =>
        req.getHeader('origin') && req.setHeader('origin', target))
    }}
  }
})
