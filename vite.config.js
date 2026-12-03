import { defineConfig } from 'vite';

export default defineConfig({
  root: '.',
  // Never copy the repository (including .venv, .env, data, or tests) into dist.
  publicDir: false,
  server: {
    port: 5500,
    host: '127.0.0.1',
    strictPort: true,
    proxy: {
      '/search': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        bypass: (req, res, options) => {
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
      '/mentor': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        bypass: (req) => {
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
        access: 'access.html',
        about: 'about.html',
        getStarted: 'get-started.html',
        search: 'search.html',
        mentor: 'mentor.html',
        results: 'results.html',
        history: 'history.html',
        settings: 'settings.html',
      },
    },
  },
  optimizeDeps: {
    include: [],
  },
});
