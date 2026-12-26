// ! [AI Note] Не_добавлять_в / удалить_из diagrammy этот компонент `BackendStartupModal`
// ! """Окно ожидания подключения и запуска FastAPI backend."""

import type React from "react";
import type { BackendStartupProgress } from "../hooks/useBackend";
import { useI18n, type TranslationKey } from "../i18n/i18n-helper";

export function BackendStartupModal({
  progress,
  retrying,
  onReconnect,
  onRetry,
}: Readonly<BackendStartupModalProps>): React.JSX.Element {
  const { t } = useI18n();
  const isFailed = progress.status === "failed";
  const isWaiting = progress.status === "idle";
  const isBusy = progress.status === "starting" || isWaiting;
  const message = progress.messageKey
    ? t(progress.messageKey)
    : progress.message;

  return (
    <div className="fixed inset-0 z-2000 flex items-center justify-center bg-black/45 p-4">
      <dialog
        open
        className="w-full max-w-110 rounded-md border border-[#aaa] bg-white p-5 shadow-2xl"
        aria-modal="true"
        aria-labelledby="backend-startup-title"
        aria-describedby="backend-startup-message"
      >
        <div className="mb-4 flex items-center gap-3">
          {isBusy && (
            <span
              className="h-5 w-5 shrink-0 animate-spin rounded-full border-2 border-[#ccc] border-t-[#333]"
              aria-hidden="true"
            />
          )}
          {isFailed && (
            <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-[#fee2e2] text-sm text-[#991b1b]">
              !
            </span>
          )}
          <h2
            id="backend-startup-title"
            className="text-base font-semibold text-[#111]"
          >
            {t(
              isFailed
                ? "Backend.Startup.FailedTitle"
                : "Backend.Startup.Title",
            )}
          </h2>
        </div>

        <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-[#666]">
          {t(STATUS_LABELS[progress.status])}
        </p>
        <p
          id="backend-startup-message"
          className="mb-3 min-h-10 text-sm text-[#444]"
          role="status"
          aria-live="polite"
        >
          {message}
        </p>

        {isWaiting && (
          <p className="mb-4 text-xs text-[#666]" aria-live="polite">
            {t("Backend.Startup.RetryIn", {
              seconds: progress.retryInSeconds ?? 0,
            })}
          </p>
        )}

        {progress.error && (
          <div className="mb-4 rounded-sm border border-[#efb4b4] bg-[#fff4f4] p-3 text-xs text-[#7f1d1d]">
            {progress.error}
          </div>
        )}

        {(isWaiting || isFailed) && (
          <div className="flex justify-end">
            <button
              type="button"
              className="h-8 cursor-pointer rounded-sm border border-[#999] bg-[#f4f4f4] px-4 text-sm text-[#111] hover:bg-[#e8e8e8] disabled:cursor-wait disabled:opacity-60"
              onClick={isWaiting ? onReconnect : onRetry}
              disabled={retrying}
            >
              {t(
                isWaiting
                  ? "Backend.Startup.Reconnect"
                  : "Backend.Startup.Retry",
              )}
            </button>
          </div>
        )}
      </dialog>
    </div>
  );
}

const STATUS_LABELS: Record<BackendStartupProgress["status"], TranslationKey> =
  {
    idle: "Backend.Status.Idle",
    starting: "Backend.Status.Starting",
    ready: "Backend.Status.Ready",
    failed: "Backend.Status.Failed",
  };

interface BackendStartupModalProps {
  progress: BackendStartupProgress;
  retrying: boolean;
  onReconnect: () => void;
  onRetry: () => void;
}
