import path from "path"
import { defineConfig } from "vite"
import react from "@vitejs/plugin-react"
import tailwindcss from "@tailwindcss/vite"

const host = process.env.TAURI_DEV_HOST
const stableDesktop = process.env.TRW_STABLE_DESKTOP === "1" || process.env.TRW_DISABLE_HMR === "1"

// https://vitejs.dev/config/
export default defineConfig(async () => ({
  plugins: [react({ fastRefresh: !stableDesktop }), tailwindcss()],

  resolve: {
    alias: { "@": path.resolve(__dirname, "./src") },
  },

  clearScreen: false,
  server: {
    port: 1420,
    strictPort: true,
    host: host || false,
    hmr: stableDesktop
      ? false
      : host
        ? { protocol: "ws", host, port: 1421, overlay: false }
        : { overlay: false },
    watch: stableDesktop
      ? { ignored: ["**/*"] }
      : {
          ignored: [
            "**/src-tauri/**",
            "**/stockmonitor_embedded/**",
            "**/raw/**",
            "**/wiki/**",
            "**/reports/**",
            "**/data/**",
            "**/logs/**",
            "**/.protoc/**",
            "**/target/**",
            "**/dist/**",
          ],
        },
  },

  test: {
    environment: "node",
  },
}))
