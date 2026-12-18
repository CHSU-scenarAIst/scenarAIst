import { spawn } from "node:child_process";

const npmCommand = process.platform === "win32" ? "npm.cmd" : "npm";
const useShell = process.platform === "win32";
const scripts = ["run:front", "run:back"];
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
    process.stderr.write("Не удалось запустить " + script + ": " + error.message + "\n");
    process.exitCode = 1;
  });

  child.on("exit", (code, signal) => {
    if (!stopping && code !== 0) {
      process.stderr.write(
        script + " завершился с кодом " + (code ?? signal ?? "unknown") +
        "; остальные процессы продолжают работу.\n",
      );
      process.exitCode = 1;
    }
  });

  return child;
}

process.on("SIGINT", () => stopAll("SIGINT"));
process.on("SIGTERM", () => stopAll("SIGTERM"));

// Both processes start independently. The frontend handles backend absence
// by keeping its connection dialog open until the API becomes available.
for (const script of scripts) {
  startScript(script);
}
