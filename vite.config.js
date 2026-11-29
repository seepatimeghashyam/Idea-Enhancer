import { defineConfig } from 'vite';

export default defineConfig({
  root: '.',
  publicDir: '.',
  server: {
    port: 5500,
    host: '127.0.0.1',
    strictPort: true,
    proxy: {
      '/search': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        bypass: (req, res, options) => {
          // Don't proxy HTML files or static assets
          if (req.url && (req.url.endsWith('.html') || req.url.includes('.'))) {
            return req.url;
          }
        },
      },
      '/live-search': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        bypass: (req, res, options) => {
          if (req.url && (req.url.endsWith('.html') || req.url.includes('.'))) {
            return req.url;
          }
        },
      },
      '/enhance': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        bypass: (req, res, options) => {
          if (req.url && (req.url.endsWith('.html') || req.url.includes('.'))) {
            return req.url;
          }
        },
      },
      '/export': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        bypass: (req, res, options) => {
          if (req.url && (req.url.endsWith('.html') || req.url.includes('.'))) {
            return req.url;
          }
        },
      },
      '/health': 'http://127.0.0.1:8000',
      '/ready': 'http://127.0.0.1:8000',
      '/stats': 'http://127.0.0.1:8000',
      '/models': 'http://127.0.0.1:8000',
      '/providers': 'http://127.0.0.1:8000',
      '/v2': 'http://127.0.0.1:8000',
    },
  },
  build: {
    outDir: 'dist',
    emptyOutDir: true,
    minify: 'esbuild',
    rollupOptions: {
      input: {
        index: 'index.html',
      },
    },
  },
  optimizeDeps: {
    include: [],
  },
});