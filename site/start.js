import { execFileSync, spawn } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { build } from "vite";

const siteDirectory = path.dirname(fileURLToPath(import.meta.url));

if (process.argv.includes("--pull")) {
  execFileSync("git", ["pull"], {
    cwd: path.dirname(siteDirectory),
    stdio: "inherit",
  });
}

await build({
  configFile: path.join(siteDirectory, "vite.config.js"),
  root: siteDirectory,
});

const server = spawn(
  process.execPath,
  [
    path.join(siteDirectory, "node_modules", "sirv-cli", "bin.js"),
    "dist",
    "--host",
    "127.0.0.1",
    "--port",
    "4173",
    "--single",
  ],
  {
    cwd: siteDirectory,
    stdio: "inherit",
    windowsHide: true,
  },
);

server.on("error", (error) => {
  console.error("Failed to start the website server:", error);
  process.exitCode = 1;
});

server.on("exit", (code, signal) => {
  process.exitCode = code ?? (signal ? 1 : 0);
});

for (const signal of ["SIGINT", "SIGTERM"]) {
  process.on(signal, () => server.kill(signal));
}
