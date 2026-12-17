// ! """Клиентский API пользовательского интерфейса для HTTP backend."""

import { useMemo } from "react";

export interface CsvParseResult {
  task: string;
  minSteps: string;
  instruct: string;
}

export interface BackendStartupProgress {
  status: "idle" | "starting" | "ready" | "failed";
  stage: "waiting" | "configuration" | "collections" | "agent" | "ready" | "failed";
  message: string;
  current: number;
  total: number;
  error?: string;
}

export interface BackendStartupConnection {
  ready: Promise<void>;
  close: () => void;
}

export interface BackendApi {
  // * Разобрать пользовательскую строку CSV.
  readAsCSV: (text: string) => CsvParseResult;
  // * Прочитать существующий сценарий по имени или пути.
  readAsBackRequest: (task: string) => Promise<string | null>;
  // * Подключиться к потоку запуска backend и инициировать загрузку.
  startBackend: (onProgress: (progress: BackendStartupProgress) => void) => BackendStartupConnection;
  // * Создать один сценарий.
  createOne: (
    uid: string,
    task: string,
    minSteps: string,
    instruct: string,
  ) => Promise<string>;
  // ! [AI Note] Секция не_добавлять_в / удалить_из документации
  copyToClipboard: (text: string) => Promise<void>;
  clipboardText: () => Promise<string>;
}

// * Разобрать одну строку CSV, включая кавычки и экранированные кавычки.
function parseCsvRecord(value: string): string[] {
  const fields: string[] = [];
  let field = "";
  let quoted = false;

  for (let index = 0; index < value.length; index += 1) {
    const character = value[index];

    if (quoted) {
      if (character === '"' && value[index + 1] === '"') {
        field += '"';
        index += 1;
      } else if (character === '"') {
        quoted = false;
      } else {
        field += character;
      }
    } else if (character === '"' && field.length === 0) {
      quoted = true;
    } else if (character === ",") {
      fields.push(field.trim());
      field = "";
    } else if (character === "\n" || character === "\r") {
      break;
    } else {
      field += character;
    }
  }

  fields.push(field.trim());
  return fields;
}

// * Хук связывает интерфейс с FastAPI и предоставляет операции буфера обмена.
export function useBackend(): BackendApi {
  return useMemo(
    () => ({
      readAsCSV(text: string): CsvParseResult {
        const [task = "", rawMinSteps = "", instruct = ""] =
          parseCsvRecord(text);
        const minSteps = /^-?\d+$/.test(rawMinSteps) ? rawMinSteps : "-1";

        return { task, minSteps, instruct };
      },

      // * Попытаться прочитать существующий JSON-сценарий через FastAPI.
      async readAsBackRequest(path: string): Promise<string | null> {
        const response = await fetch("/api/scenarios/read", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({ path }),
        });

        if (response.status === 404) {
          return null;
        }

        const body = await response.text();
        if (!response.ok) {
          throw new Error(body || `Ошибка backend: HTTP ${response.status}`);
        }

        return body;
      },

      // * Получить поток статусов и запустить backend после подключения к FastAPI.
      startBackend(
        onProgress: (progress: BackendStartupProgress) => void,
      ): BackendStartupConnection {
        const events = new EventSource("/api/backend/events");
        const controller = new AbortController();
        let startRequested = false;
        let settled = false;

        let resolveReady: (() => void) | undefined;
        let rejectReady: ((error: Error) => void) | undefined;
        const ready = new Promise<void>((resolve, reject) => {
          resolveReady = resolve;
          rejectReady = reject;
        });

        const handleProgress = (progress: BackendStartupProgress): void => {
          onProgress(progress);

          if (progress.status === "ready" && !settled) {
            settled = true;
            resolveReady?.();
            events.close();
          } else if (progress.status === "failed" && !settled) {
            settled = true;
            rejectReady?.(new Error(progress.error || progress.message));
            events.close();
          }
        };

        events.onmessage = (event: MessageEvent<string>): void => {
          try {
            handleProgress(JSON.parse(event.data) as BackendStartupProgress);
          } catch (error) {
            if (error instanceof SyntaxError) {
              console.error("Некорректное событие запуска backend:", error);
            }
          }
        };

        events.onopen = (): void => {
          if (startRequested) {
            return;
          }

          startRequested = true;
          void fetch("/api/backend/start", {
            method: "POST",
            signal: controller.signal,
          })
            .then(async (response) => {
              if (!response.ok) {
                throw new Error(`Не удалось запустить backend: HTTP ${response.status}`);
              }
              handleProgress((await response.json()) as BackendStartupProgress);
            })
            .catch((error: unknown) => {
              if (controller.signal.aborted || settled) {
                return;
              }

              settled = true;
              events.close();
              rejectReady?.(
                error instanceof Error ? error : new Error("Не удалось подключиться к backend."),
              );
            });
        };

        return {
          ready,
          close(): void {
            controller.abort();
            events.close();
          },
        };
      },

      // * Отправить задачу агенту через FastAPI.
      async createOne(
        _uid: string,
        task: string,
        minSteps: string,
        instruct: string,
      ): Promise<string> {
        const response = await fetch("/api/scenarios/generate", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            task,
            min_steps: Number(minSteps),
            instruct,
          }),
        });

        const body = await response.text();
        if (!response.ok) {
          throw new Error(body || `Ошибка backend: HTTP ${response.status}`);
        }

        return body;
      },

      async copyToClipboard(text: string): Promise<void> {
        await navigator.clipboard.writeText(text);
      },

      async clipboardText(): Promise<string> {
        return navigator.clipboard.readText();
      },
    }),
    [],
  );
}
