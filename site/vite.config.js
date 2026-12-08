import { defineConfig } from "vite";

export default defineConfig({
  publicDir: "../assests/images",
  server: {
    allowedHosts: ["cambridge.kontrolde.com"],
    host: "127.0.0.1",
    port: 3173,
    strictPort: true,
  },
});
