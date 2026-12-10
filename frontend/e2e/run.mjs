// Own both disposable processes and stop only their recorded PIDs on Windows.
import { spawn, spawnSync } from "node:child_process";
import net from "node:net";
import { once } from "node:events";
import { resolve } from "node:path";

const cwd = resolve(import.meta.dirname, "..");
const processes = [];
const available = (port) => new Promise((ok, fail) => {
  const server = net.createServer();
  server.once("error", fail);
  server.listen(port, "127.0.0.1", () => server.close(ok));
});
const ready = async (url, seconds) => {
  for (let i = 0; i < seconds * 4; i++) {
    try { if ((await fetch(url, { signal: AbortSignal.timeout(1000) })).ok) return; }
    catch { /* wait for the process we started */ }
    await new Promise((done) => setTimeout(done, 250));
  }
  throw new Error(`Synthetic E2E server unavailable: ${url}`);
};
const start = (args, env = process.env) => {
  const child = spawn(process.execPath, args, { cwd, env, windowsHide: true, stdio: "ignore" });
  processes.push(child);
  return child;
};
const stop = async (child) => {
  if (!child.pid || child.exitCode !== null) return;
  if (process.platform === "win32") {
    const result = spawnSync("taskkill.exe", ["/PID", String(child.pid), "/T", "/F"],
      { windowsHide: true, timeout: 5_000, encoding: "utf8" });
    if (result.status !== 0 && child.exitCode === null) child.kill();
  } else {
    child.kill("SIGTERM");
  }
};
let exitCode = 1;
try {
  await available(38080);
  await available(3100);
  start(["e2e/synthetic-api.mjs"]);
  await ready("http://127.0.0.1:38080/health", 20);
  start(["node_modules/next/dist/bin/next", "dev", "--hostname", "127.0.0.1", "--port", "3100"],
    { ...process.env, NEXT_PUBLIC_API_URL: "http://127.0.0.1:38080/api/v1", FIN_E2E_NEXT_DIST: ".next-e2e" });
  await ready("http://127.0.0.1:3100/login", 120);
  if (process.argv.includes("--preview")) {
    process.stdout.write("Synthetic preview ready on http://127.0.0.1:3100\n");
    await new Promise((done) => {
      process.once("SIGINT", done);
      process.once("SIGTERM", done);
    });
    exitCode = 0;
  } else {
    const testArgs = process.argv.slice(2);
    const test = spawn(process.execPath, ["node_modules/@playwright/test/cli.js", "test", ...testArgs],
      { cwd, stdio: "inherit", windowsHide: true,
        env: { ...process.env, FIN_VISUAL_CAPTURE: testArgs.includes("visual-catalog.spec.ts") ? "1" : "0" } });
    const [status] = await once(test, "exit");
    exitCode = status ?? 1;
  }
} catch (error) {
  process.stderr.write(`${error instanceof Error ? error.message : "E2E setup failed"}\n`);
} finally {
  for (const child of processes.reverse()) await stop(child);
}
process.exit(exitCode);
