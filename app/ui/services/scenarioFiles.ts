import { LocalizedError } from "../i18n/errors";

interface WritableFile {
  write(content: string): Promise<void>;
  close(): Promise<void>;
  abort(): Promise<void>;
}

interface BrowserFileHandle {
  getFile(): Promise<File>;
  createWritable(): Promise<WritableFile>;
}

interface BrowserDirectoryHandle {
  getFileHandle(
    name: string,
    options?: Readonly<{ create?: boolean }>,
  ): Promise<BrowserFileHandle>;
}

interface DirectoryPickerWindow extends Window {
  showDirectoryPicker?: (
    options: Readonly<{ mode: "readwrite" }>,
  ) => Promise<BrowserDirectoryHandle>;
}

export async function readLinesFromFile(file: File): Promise<string[]> {
  const contents = await file.text();
  return contents
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => line.length > 0);
}

export async function readScenario(file: File): Promise<string> {
  const contents = await file.text();
  try {
    JSON.parse(contents);
  } catch {
    throw new LocalizedError("Scenario.Read.InvalidJson", { name: file.name });
  }
  return contents;
}

export async function saveScenarioFile(
  contents: string,
  suggestedName: string,
): Promise<void> {
  const baseName = suggestedName
    .replace(/\.json$/i, "")
    .replace(/[<>:"|?*]/g, "_")
    .replaceAll("/", "_")
    .replaceAll(String.fromCodePoint(92), "_")
    .split("")
    .map((character) => (character.charCodeAt(0) < 32 ? "_" : character))
    .join("")
    .trim();
  const fileName = (baseName || "scenario") + ".json";
  const picker = (window as DirectoryPickerWindow).showDirectoryPicker;

  if (typeof picker !== "function") {
    downloadFile(contents, fileName);
    return;
  }

  const directory = await picker.call(window, { mode: "readwrite" });
  let previousContents: string | undefined;

  try {
    const existingFile = await directory.getFileHandle(fileName);
    previousContents = await (await existingFile.getFile()).text();
  } catch (error) {
    if (!isNotFoundError(error)) throw error;
  }

  if (previousContents !== undefined) {
    await writeFile(directory, fileName + ".bak", previousContents);
  }

  // The browser commits staged contents when the writable stream is closed.
  await writeFile(directory, fileName, contents);
}

async function writeFile(
  directory: BrowserDirectoryHandle,
  name: string,
  contents: string,
): Promise<void> {
  const handle = await directory.getFileHandle(name, { create: true });
  const writable = await handle.createWritable();
  try {
    await writable.write(contents);
    await writable.close();
  } catch (error) {
    await writable.abort().catch(() => undefined);
    throw error;
  }
}

function isNotFoundError(error: unknown): boolean {
  return error instanceof DOMException && error.name === "NotFoundError";
}

function downloadFile(contents: string, fileName: string): void {
  const blob = new Blob([contents], { type: "application/json;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = fileName;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1_000);
}
