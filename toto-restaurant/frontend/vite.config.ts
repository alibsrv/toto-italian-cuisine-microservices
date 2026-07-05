import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Dev server on port 3000 to match the gateway CORS allow-list and the
// docker-compose frontend service.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    host: true,
  },
})
