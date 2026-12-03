import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

const proxy = { "/api": process.env.CHATMIND_API_TARGET ?? "http://127.0.0.1:8000" };

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy },
  preview: { port: 4173, proxy },
  test: { environment: "jsdom" },
});
