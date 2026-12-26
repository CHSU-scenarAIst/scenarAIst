// ! """Клиентский API пользовательского интерфейса для HTTP backend."""

import Papa from "papaparse";
import { useMemo } from "react";
import type { TranslationKey } from "../i18n/i18n-helper";
import { LocalizedError } from "../i18n/errors";

const API_BASE_URL = import.meta.env.TAURI_ENV_PLATFORM
  ? "http://127.0.0.1:8000"
  : "";

const backendUrl = (path: string): string => `${API_BASE_URL}${path}`;

interface CsvParseResult {
  task: string;
  minSteps: string;
  instruct: string;
}

export interface BackendStartupProgress {
  status: "idle" | "starting" | "ready" | "failed";
  message: string;
  messageKey?: TranslationKey;
  error?: string;
  retryInSeconds?: number;
}

export interface BackendStartupConnection {
  ready: Promise<void>;
  reconnect: () => void;
  close: () => void;
}

interface BackendStartupOptions {
  onDisconnected?: () => void;
}

interface BackendApi {
  readAsCSV: (text: string) => CsvParseResult;
  startBackend: (
    onProgress: (progress: BackendStartupProgress) => void,
    options?: BackendStartupOptions,
  ) => BackendStartupConnection;
  retryBackend: () => Promise<void>;
  createOne: (
    uid: string,
    task: string,
    minSteps: string,
    instruct: string,
  ) => Promise<string>;
  copyToClipboard: (text: string) => Promise<void>;
  clipboardText: () => Promise<string>;
}

const INITIAL_RETRY_DELAY_MS = 1_000;
const MAX_RETRY_DELAY_MS = 30_000;
const HEALTH_TIMEOUT_MS = 5_000;

export function useBackend(): BackendApi {
  return useMemo(
    () => ({
      readAsCSV(text: string): CsvParseResult {
        const result = Papa.parse<string[]>(text, {
          delimiter: ",",
          skipEmptyLines: false,
        });

        if (result.errors.length > 0) {
          throw new Error(result.errors[0].message);
        }

        const [task = "", rawMinSteps = "", instruct = ""] =
          result.data[0] ?? [];
        const minSteps = /^-?\d+$/.test(rawMinSteps) ? rawMinSteps : "-1";

        return { task, minSteps, instruct };
      },

      startBackend(
        onProgress: (progress: BackendStartupProgress) => void,
        options: BackendStartupOptions = {},
      ): BackendStartupConnection {
        const lifecycle = new AbortController();
        let eventSource: EventSource | null = null;
        let retryTimer: ReturnType<typeof setTimeout> | null = null;
        let attemptController: AbortController | null = null;
        let retryDelay = INITIAL_RETRY_DELAY_MS;
        let readyReached = false;
        let disconnectedNotified = false;
        let resolveReady: (() => void) | undefined;

        const ready = new Promise<void>((resolve) => {
          resolveReady = resolve;
        });

        const clearRetry = (): void => {
          if (retryTimer !== null) {
            clearTimeout(retryTimer);
            retryTimer = null;
          }
        };

        const closeEvents = (): void => {
          eventSource?.close();
          eventSource = null;
        };

        const notifyDisconnected = (): void => {
          if (!readyReached || disconnectedNotified) return;
          disconnectedNotified = true;
          options.onDisconnected?.();
        };

        const publish = (progress: BackendStartupProgress): void => {
          if (progress.status === "ready") {
            readyReached = true;
            disconnectedNotified = false;
            clearRetry();
            retryDelay = INITIAL_RETRY_DELAY_MS;
            resolveReady?.();
          }
          onProgress(progress);
        };

        const scheduleReconnect = (): void => {
          if (lifecycle.signal.aborted || retryTimer !== null) return;

          notifyDisconnected();
          closeEvents();
          const delay = retryDelay;
          retryDelay = Math.min(retryDelay * 2, MAX_RETRY_DELAY_MS);
          const deadline = Date.now() + delay;

          const updateCountdown = (): void => {
            if (lifecycle.signal.aborted) return;

            const remaining = Math.max(
              0,
              Math.ceil((deadline - Date.now()) / 1_000),
            );
            publish({
              status: "idle",
              message: "",
              messageKey: "Backend.Startup.Unavailable",
              retryInSeconds: remaining,
            });

            if (remaining === 0) {
              retryTimer = setTimeout(() => {
                retryTimer = null;
                void connect();
              }, 0);
            } else {
              retryTimer = setTimeout(() => {
                retryTimer = null;
                updateCountdown();
              }, 1_000);
            }
          };

          updateCountdown();
        };

        const openEvents = (): void => {
          if (lifecycle.signal.aborted) return;

          closeEvents();
          const source = new EventSource(backendUrl("/api/events"));
          eventSource = source;

          source.onopen = (): void => {
            retryDelay = INITIAL_RETRY_DELAY_MS;
          };

          source.onmessage = (event: MessageEvent<string>): void => {
            try {
              publish(JSON.parse(event.data) as BackendStartupProgress);
            } catch (error) {
              if (error instanceof SyntaxError) {
                console.error("Некорректное событие запуска backend:", error);
              }
            }
          };

          source.onerror = (): void => {
            if (eventSource !== source || lifecycle.signal.aborted) return;
            source.close();
            eventSource = null;
            scheduleReconnect();
          };
        };

        const connect = async (): Promise<void> => {
          if (lifecycle.signal.aborted) return;

          clearRetry();
          const attempt = new AbortController();
          attemptController = attempt;
          let timedOut = false;
          const timeout = setTimeout(() => {
            timedOut = true;
            attempt.abort();
          }, HEALTH_TIMEOUT_MS);

          try {
            const response = await fetch(backendUrl("/api/health"), {
              signal: attempt.signal,
            });
            if (!response.ok) {
              throw new Error(
                "Backend health check failed: HTTP " + response.status,
              );
            }

            const progress = (await response.json()) as BackendStartupProgress;
            if (lifecycle.signal.aborted || attempt.signal.aborted) return;

            publish(progress);
            openEvents();
          } catch {
            if (lifecycle.signal.aborted) return;
            if (attempt.signal.aborted && !timedOut) return;
            scheduleReconnect();
          } finally {
            clearTimeout(timeout);
            if (attemptController === attempt) attemptController = null;
          }
        };

        void connect();

        return {
          ready,
          reconnect(): void {
            if (lifecycle.signal.aborted) return;
            clearRetry();
            closeEvents();
            attemptController?.abort();
            retryDelay = INITIAL_RETRY_DELAY_MS;
            publish({
              status: "starting",
              message: "",
              messageKey: "Backend.Startup.Reconnecting",
            });
            void connect();
          },
          close(): void {
            lifecycle.abort();
            clearRetry();
            attemptController?.abort();
            closeEvents();
          },
        };
      },

      async retryBackend(): Promise<void> {
        const response = await fetch(backendUrl("/api/retry"), {
          method: "POST",
        });
        if (!response.ok) {
          const details = await response.text();
          throw new LocalizedError("Backend.Retry.Failed", {
            details: details || "HTTP " + response.status,
          });
        }
      },

      async createOne(
        _uid: string,
        task: string,
        minSteps: string,
        instruct: string,
      ): Promise<string> {
        const response = await fetch(backendUrl("/api/scenarios/generate"), {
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
          throw new LocalizedError("Backend.Generate.Failed", {
            details: body || "HTTP " + response.status,
          });
        }

        try {
          const payload: unknown = JSON.parse(body);
          if (typeof payload === "string") return payload;

          return JSON.stringify(payload, null, 2) ?? body;
        } catch {
          return body;
        }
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
