import { spawn } from "node:child_process";

const npmCommand = process.platform === "win32" ? "npm.cmd" : "npm";
const useShell = process.platform === "win32";
const frontendUrl = "http://127.0.0.1:5173";
const children = [];

let stopping = false;

function stopAll(signal) {
  if (stopping) {
    return;
  }

  stopping = true;
  for (const child of children) {
    if (child.exitCode === null && child.signalCode === null) {
      child.kill(signal);
    }
  }
}

function startScript(script) {
  const child = spawn(npmCommand, ["run", script], {
    stdio: "inherit",
    shell: useShell,
  });

  children.push(child);

  child.on("error", (error) => {
    process.stderr.write(`Не удалось запустить ${script}: ${error.message}\n`);
    process.exitCode = 1;
    stopAll("SIGTERM");
  });

  child.on("exit", (code, signal) => {
    if (!stopping) {
      process.exitCode = code ?? (signal ? 1 : 0);
      stopAll("SIGTERM");
    }
  });

  return child;
}

async function waitForFrontend(frontend) {
  const timeoutMs = 120_000;
  const pollIntervalMs = 250;
  const startedAt = Date.now();

  while (Date.now() - startedAt < timeoutMs) {
    if (frontend.exitCode !== null || frontend.signalCode !== null) {
      throw new Error("Frontend завершился до готовности HTTP-сервера.");
    }

    try {
      const response = await fetch(frontendUrl);
      if (response.ok) {
        process.stdout.write("Frontend готов. Запуск FastAPI backend...\n");
        return;
      }
    } catch {
      // Vite is still starting.
    }

    await new Promise((resolve) => setTimeout(resolve, pollIntervalMs));
  }

  throw new Error(`Frontend не запустился за ${timeoutMs / 1000} секунд.`);
}

async function main() {
  const frontend = startScript("run:front");

  try {
    await waitForFrontend(frontend);
    startScript("run:back");
  } catch (error) {
    process.stderr.write(`${error.message}\n`);
    process.exitCode = 1;
    stopAll("SIGTERM");
  }
}

process.on("SIGINT", () => stopAll("SIGINT"));
process.on("SIGTERM", () => stopAll("SIGTERM"));

void main();
