// Independent browser E2E: disposable FastAPI + Next mirror with no .env files.
import { spawn, spawnSync } from "node:child_process";
import { copyFile, cp, mkdtemp, realpath, rm, symlink, unlink } from "node:fs/promises";
import { createServer } from "node:net";
import { tmpdir } from "node:os";
import { basename, dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const repo = resolve(dirname(fileURLToPath(import.meta.url)), "../..");
const frontend = join(repo, "frontend");
const apiPort = Number(process.env.FIN_E2E_API_PORT || 38991);
const webPort = Number(process.env.FIN_E2E_WEB_PORT || 31991);
const python = process.env.FIN_E2E_PYTHON || join(repo, ".venv", "Scripts", "python.exe");
const owned = [];

function assertPort(value) {
  if (!Number.isInteger(value) || value < 1024 || value > 65535 || value === apiPort && value === webPort)
    throw new Error("FIN_E2E_PORT_INVALID");
}

async function assertFree(port) {
  await new Promise((ok, fail) => {
    const listener = createServer();
    listener.once("error", fail);
    listener.listen(port, "127.0.0.1", () => listener.close(ok));
  });
}

function cleanEnvironment(extra = {}) {
  const names = ["PATH", "Path", "SystemRoot", "WINDIR", "TEMP", "TMP", "TMPDIR", "USERPROFILE", "HOME", "APPDATA", "LOCALAPPDATA", "COMSPEC"];
  const result = Object.fromEntries(names.filter((name) => process.env[name]).map((name) => [name, process.env[name]]));
  return { ...result, CI: "1", NEXT_TELEMETRY_DISABLED: "1", ...extra };
}

function start(file, args, cwd, env) {
  const child = spawn(file, args, { cwd, env, windowsHide: true, stdio: ["ignore", "pipe", "pipe"] });
  let output = "";
  const collect = (chunk) => { output = (output + String(chunk)).slice(-4000); };
  child.stdout.on("data", collect);
  child.stderr.on("data", collect);
  child.on("error", collect);
  owned.push(child);
  return { child, output: () => output };
}

async function ready(url, processInfo, marker, seconds) {
  const deadline = Date.now() + seconds * 1000;
  while (Date.now() < deadline) {
    if (processInfo.child.exitCode !== null) throw new Error(`${marker} exited: ${processInfo.output()}`);
    if (processInfo.output().includes(marker)) {
      try {
        const response = await fetch(url, { signal: AbortSignal.timeout(1000) });
        if (response.ok) return;
      } catch { /* still starting */ }
    }
    await new Promise((done) => setTimeout(done, 300));
  }
  throw new Error(`${marker} unavailable: ${processInfo.output()}`);
}

async function stop(child) {
  if (!child.pid || child.exitCode !== null) return;
  if (process.platform === "win32") {
    const result = spawnSync("taskkill.exe", ["/PID", String(child.pid), "/T", "/F"],
      { windowsHide: true, timeout: 10_000, stdio: "ignore" });
    if (result.status !== 0 && child.exitCode === null) child.kill();
  } else child.kill("SIGTERM");
  await new Promise((done) => {
    if (child.exitCode !== null) return done();
    child.once("exit", done);
    setTimeout(done, 5000);
  });
}

let mirror;
let artifacts;
let exit = 1;
try {
  assertPort(apiPort); assertPort(webPort);
  await assertFree(apiPort); await assertFree(webPort);
  mirror = await mkdtemp(join(tmpdir(), "finanalytics-e2e-browser-"));
  artifacts = await mkdtemp(join(tmpdir(), "finanalytics-e2e-artifacts-"));
  for (const directory of ["src", "public"])
    await cp(join(frontend, directory), join(mirror, directory), { recursive: true });
  await symlink(join(frontend, "node_modules"), join(mirror, "node_modules"),
    process.platform === "win32" ? "junction" : "dir");
  for (const file of ["next.config.ts", "tsconfig.json", "postcss.config.mjs", "package.json"])
    await copyFile(join(frontend, file), join(mirror, file));

  const api = start(python, ["-m", "tests.e2e.financial_control_fastapi", "--port", String(apiPort),
    "--frontend-port", String(webPort)], repo, cleanEnvironment({
      FIN_E2E_SCHEMA_REVISION: process.env.FIN_E2E_SCHEMA_REVISION || "c28e7b51d492" }));
  await ready(`http://127.0.0.1:${apiPort}/openapi.json`, api,
    "SYNTHETIC_FINANCIAL_CONTROL_READY", 90);

  const webEnv = cleanEnvironment({ NEXT_PUBLIC_API_URL: `http://127.0.0.1:${apiPort}/api/v1`,
    FIN_E2E_NEXT_DIST: ".next-financial-e2e",
    NODE_OPTIONS: `--require ${join(repo, "tests", "e2e", "loopback_guard.cjs")}` });
  const web = start(process.execPath, [join(frontend, "node_modules", "next", "dist", "bin", "next"),
    "dev", "--webpack", "--hostname", "127.0.0.1", "--port", String(webPort)], mirror, webEnv);
  await ready(`http://127.0.0.1:${webPort}/login`, web, "Ready", 120);

  const grep = process.env.FIN_E2E_GREP;
  const test = spawn(process.execPath, [join(frontend, "node_modules", "@playwright", "test", "cli.js"),
    "test", "--config", "e2e/financial-fastapi.config.ts", ...(grep ? ["--grep", grep] : [])], {
    cwd: frontend, windowsHide: true, stdio: "inherit",
    env: cleanEnvironment({ FIN_E2E_API_PORT: String(apiPort), FIN_E2E_WEB_PORT: String(webPort),
      FIN_E2E_ARTIFACTS: artifacts,
      FIN_E2E_SCHEMA_REVISION: process.env.FIN_E2E_SCHEMA_REVISION || "c28e7b51d492" }),
  });
  exit = await new Promise((done) => test.once("exit", (code) => done(code ?? 1)));
  if (exit !== 0) process.stderr.write(`Synthetic browser artifacts: ${artifacts}\n`);
} catch (error) {
  process.stderr.write(`${error instanceof Error ? error.message : "Financial browser E2E failed"}\n`);
} finally {
  for (const child of owned.reverse()) await stop(child);
  if (mirror) {
    const actual = await realpath(mirror).catch(() => null);
    const temp = await realpath(tmpdir());
    if (actual && dirname(actual) === temp && basename(actual).startsWith("finanalytics-e2e-browser-")) {
      await unlink(join(actual, "node_modules")).catch(() => {});
      await new Promise((done) => setTimeout(done, 1000));
      await rm(actual, { recursive: true, force: true, maxRetries: 8, retryDelay: 250 })
        .catch((error) => process.stderr.write(`Disposable mirror cleanup pending: ${error.code}\n`));
    }
  }
}
process.exit(exit);
