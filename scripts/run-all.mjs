import { spawn } from "node:child_process";

const npmCommand = process.platform === "win32" ? "npm.cmd" : "npm";
const useShell = process.platform === "win32";
const scripts = ["run:back", "run:front"];
const processes = scripts.map((script) => ({
  script,
  child: spawn(npmCommand, ["run", script], {
    stdio: "inherit",
    shell: useShell,
  }),
}));

let stopping = false;

function stopAll(signal) {
  if (stopping) {
    return;
  }

  stopping = true;
  for (const { child } of processes) {
    if (child.exitCode === null && child.signalCode === null) {
      child.kill(signal);
    }
  }
}

for (const { script, child } of processes) {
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
}

process.on("SIGINT", () => stopAll("SIGINT"));
process.on("SIGTERM", () => stopAll("SIGTERM"));
