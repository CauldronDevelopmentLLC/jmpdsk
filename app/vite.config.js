import {defineConfig} from 'vite'
import vue from '@vitejs/plugin-vue'

// Dev: everything but the app's own files goes to the jmpdsk server
const target = process.env.JMPDSK_SERVER || 'http://localhost:8253'

export default defineConfig({
  plugins: [vue()],
  // Not lowered for older browsers: esbuild 0.25 lowering `r ||= {}` while
  // minifying drops `let r` and leaves `i = {}`, which breaks xterm.js (vi's
  // mode queries threw and stopped its keyboard input)
  build: {target: 'es2022'},
  server: {
    fs: {allow: ['..']},  // the chart engine in ../widgets
    proxy: {'^/(?!@|src/|node_modules/|index\\.html|$)': {
      target, changeOrigin: true,
      // The server's /_remote/* only takes requests from its own origin
      configure: proxy => proxy.on('proxyReq', req =>
        req.getHeader('origin') && req.setHeader('origin', target))
    }}
  }
})
