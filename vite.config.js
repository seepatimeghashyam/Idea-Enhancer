import { defineConfig } from 'vite';

export default defineConfig({
  root: '.',
  // Never copy the repository (including .venv, .env, data, or tests) into dist.
  publicDir: false,
  server: {
    port: 5500,
    host: '127.0.0.1',
    strictPort: true,
    watch: {
      ignored: [
        '**/.git/**',
        '**/node_modules/**',
        '**/.venv/**',
        '**/venv/**',
        '**/chroma_db/**',
        '**/data/**',
        '**/dist/**',
      ],
    },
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
      '/health': 'http://127.0.0.1:8000',
    },
  },
  build: {
    outDir: 'dist',
    emptyOutDir: true,
    minify: 'esbuild',
    rollupOptions: {
      input: {
        index: 'index.html',
        results: 'results.html',
        enhance: 'enhance.html',
      },
    },
  },
  optimizeDeps: {
    include: [],
  },
});
