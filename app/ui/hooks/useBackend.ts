// ! """Клиентский API пользовательского интерфейса для HTTP backend."""

import { useMemo } from "react";

export interface CsvParseResult {
  task: string;
  minSteps: string;
  instruct: string;
}

export interface BackendStartupProgress {
  status: "idle" | "starting" | "ready" | "failed";
  stage:
    | "waiting"
    | "configuration"
    | "collections"
    | "agent"
    | "ready"
    | "failed";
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
  // * Дождаться backend и получать этапы его самостоятельного запуска.
  startBackend: (
    onProgress: (progress: BackendStartupProgress) => void,
  ) => BackendStartupConnection;
  // * Повторить неудачную инициализацию backend.
  retryBackend: () => Promise<void>;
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

      // * Дождаться запуска backend и подписаться на его SSE-события.
      startBackend(
        onProgress: (progress: BackendStartupProgress) => void,
      ): BackendStartupConnection {
        const controller = new AbortController();
        let events: EventSource | null = null;
        let settled = false;
        let waiting = false;
        let resolveReady: (() => void) | undefined;

        const ready = new Promise<void>((resolve) => {
          resolveReady = resolve;
        });

        const handleProgress = (progress: BackendStartupProgress): void => {
          onProgress(progress);

          if (progress.status === "ready" && !settled) {
            settled = true;
            resolveReady?.();
            events?.close();
          }
        };

        const delay = (): Promise<void> =>
          new Promise((resolve) => setTimeout(resolve, 500));

        const connect = async (): Promise<void> => {
          while (!controller.signal.aborted && !settled) {
            try {
              // Poll health until the independently started backend is reachable.
              const response = await fetch("/api/health", {
                signal: controller.signal,
              });
              if (!response.ok) {
                throw new Error(
                  "Backend health check failed: HTTP " + response.status,
                );
              }

              waiting = false;
              handleProgress((await response.json()) as BackendStartupProgress);
              if (settled || controller.signal.aborted) {
                return;
              }

              const source = new EventSource("/api/backend/events");
              events = source;
              source.onmessage = (event: MessageEvent<string>): void => {
                try {
                  handleProgress(
                    JSON.parse(event.data) as BackendStartupProgress,
                  );
                } catch (error) {
                  if (error instanceof SyntaxError) {
                    console.error(
                      "Некорректное событие запуска backend:",
                      error,
                    );
                  }
                }
              };
              source.onerror = (): void => {
                // A proxy error may permanently close EventSource. Resume health
                // polling so the UI can reconnect if the backend starts later.
                if (
                  source.readyState === EventSource.CLOSED &&
                  !settled &&
                  !controller.signal.aborted
                ) {
                  source.close();
                  if (events === source) {
                    events = null;
                  }
                  void delay().then(connect);
                }
              };
              return;
            } catch {
              if (controller.signal.aborted || settled) {
                return;
              }

              if (!waiting) {
                waiting = true;
                onProgress({
                  status: "idle",
                  stage: "waiting",
                  message: "Ожидание подключения к backend...",
                  current: 0,
                  total: 0,
                });
              }
            }

            await delay();
          }
        };

        void connect();

        return {
          ready,
          close(): void {
            controller.abort();
            events?.close();
          },
        };
      },

      // * Повторить инициализацию после ошибки сборки агента.
      async retryBackend(): Promise<void> {
        const response = await fetch("/api/backend/retry", {
          method: "POST",
        });
        if (!response.ok) {
          const details = await response.text();
          throw new Error(
            details ||
              "Не удалось повторить запуск backend: HTTP " + response.status,
          );
        }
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
