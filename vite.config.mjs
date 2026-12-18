import { defineConfig } from 'vite';

// Frontend and legal API share a single origin; only Vite needs forwarding.
const backend = 'http://127.0.0.1:5000';
const proxy = Object.fromEntries(['/api', '/open-dpt', '/job-status', '/experiments'].map(path => [path, { target: backend, changeOrigin: true }]));
const domain = process.env.GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN;
const name = process.env.CODESPACE_NAME;
const allowedHosts = name && domain ? [`${name}-5173.${domain}`] : [];
export default defineConfig({
  server: { port: 5173, strictPort: true, allowedHosts, proxy },
  preview: { proxy },
});
