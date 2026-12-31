import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

export default defineConfig({
  plugins: [react()],
  // While developing, pass data requests on to the Python server.
  server: { proxy: { '/events': 'http://127.0.0.1:8000' } },
});
