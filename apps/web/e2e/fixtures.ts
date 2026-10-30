import { test as base, expect } from "@playwright/test";
import { spawn } from "node:child_process";
import { randomUUID } from "node:crypto";
import path from "node:path";
import { setTimeout as delay } from "node:timers/promises";

const API_URL = "http://127.0.0.1:8125";
type Sandbox = { session_id: string; storage_url: string; pdf_sha256: string };

export const test = base.extend<{}, { sandbox: Sandbox }>({
  sandbox: [async ({}, use) => {
    const session_id = randomUUID();
    const python = process.env.E2E_PYTHON ?? path.resolve(
      "../api/.venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python",
    );
    const child = spawn(python, ["e2e/api_server.py"], {
      env: { ...process.env, E2E_SESSION_ID: session_id },
      stdio: ["pipe", "pipe", "pipe"],
      windowsHide: true,
    });
    let logs = "";
    child.stdout.on("data", (data) => { logs = (logs + data).slice(-12_000); });
    child.stderr.on("data", (data) => { logs = (logs + data).slice(-12_000); });
    child.stdin.on("error", () => {});
    let failure: Error | undefined;
    child.on("error", (error) => { failure = error; });
    const exited = new Promise<void>((resolve) => child.once("close", () => resolve()));

    try {
      let sandbox: Sandbox | undefined;
      const deadline = Date.now() + 45_000;
      while (Date.now() < deadline) {
        if (failure || child.exitCode !== null) {
          throw new Error(`A API isolada não iniciou: ${failure?.message ?? logs}`);
        }
        try {
          const response = await fetch(`${API_URL}/_e2e/identity`, { signal: AbortSignal.timeout(1_000) });
          if (response.ok) {
            const identity: Sandbox = await response.json();
            if (identity.session_id !== session_id) throw new Error("A porta 8125 pertence a outro processo");
            sandbox = identity;
            break;
          }
        } catch (error) {
          if (error instanceof Error && error.message.includes("outro processo")) throw error;
        }
        await delay(200);
      }
      if (!sandbox) throw new Error(`A API isolada não ficou pronta: ${logs}`);
      await use(sandbox);
    } finally {
      // EOF permite ao Python encerrar o servidor e remover só o banco criado por esta execução.
      child.stdin.end();
      const stopped = await Promise.race([exited.then(() => true), delay(10_000, undefined, { ref: false }).then(() => false)]);
      if (!stopped) {
        child.kill();
        throw new Error(`A API isolada não encerrou normalmente: ${logs}`);
      }
      if (child.exitCode && !failure) throw new Error(`A API isolada terminou com erro: ${logs}`);
    }
  }, { scope: "worker", auto: true, timeout: 60_000 }],
  context: async ({ context, sandbox }, use) => {
    const allowed = new Set(["http://127.0.0.1:3020", API_URL, sandbox.storage_url]);
    const external: string[] = [];
    await context.route("**/*", (route) => {
      const url = new URL(route.request().url());
      if (["blob:", "data:"].includes(url.protocol) || allowed.has(url.origin)) return route.continue();
      external.push(url.origin);
      return route.abort("blockedbyclient");
    });
    await use(context);
    expect(external, "O navegador deve acessar somente os serviços locais do E2E").toEqual([]);
  },
});

export { expect };
