import path from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

// Testes unitários (Vitest). Os E2E ficam com o Playwright; aqui só entram `*.test.ts(x)` de lib/ e components/.
export default defineConfig({
  resolve: {
    alias: { "@": path.resolve(fileURLToPath(new URL(".", import.meta.url))) },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./vitest.setup.ts"],
    include: ["lib/**/*.test.{ts,tsx}", "components/**/*.test.{ts,tsx}"],
    css: false,
    clearMocks: true,
  },
});
