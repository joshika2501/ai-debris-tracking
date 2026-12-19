import { writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const baseUrl = process.env.DEBRIS_API_BASE_URL || "";
const endpoints = process.env.DEBRIS_API_ENDPOINTS ? JSON.parse(process.env.DEBRIS_API_ENDPOINTS) : {};
const refreshIntervalMs = Number(process.env.DEBRIS_API_REFRESH_MS || 0);
const timeoutMs = Number(process.env.DEBRIS_API_TIMEOUT_MS || 15000);
const realtime = process.env.DEBRIS_API_REALTIME_URL ? {
  url: process.env.DEBRIS_API_REALTIME_URL,
  transport: process.env.DEBRIS_API_REALTIME_TRANSPORT || "websocket",
} : null;
const config = { baseUrl, endpoints, refreshIntervalMs, timeoutMs, realtime };
const target = resolve(here, "..", "runtime-config.js");
await writeFile(target, `/* Generated from environment variables. */\nwindow.DEBRIS_AI_RUNTIME_CONFIG = Object.freeze(${JSON.stringify(config)});\n`, "utf8");
console.log(`Wrote frontend runtime configuration to ${target}`);
