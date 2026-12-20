// ! """Окно отображения этапов запуска FastAPI backend."""
// TODO Компонент готов, упростить стили.

import type React from "react";
import type { BackendStartupProgress } from "../hooks/useBackend";
import { type Language, tr } from "../i18n/i18n-helper";

export function BackendStartupModal({
  // * Прогресс загрузки обработчика сигналов пользовательского интерфейса.
  progress,
  // * TODO...
  onRetry,
  // ! [AI Note] Не_добавлять_в / удалить_из документации
  language,
}: Readonly<BackendStartupModalProps>): React.JSX.Element {
  const activeStage = STAGES.indexOf(progress.stage as (typeof STAGES)[number]);
  const isReady = progress.status === "ready";
  const isFailed = progress.status === "failed";
  const hasCollectionProgress =
    progress.stage === "collections" && progress.total > 0;
  const percentage = hasCollectionProgress
    ? Math.min(100, Math.round((progress.current / progress.total) * 100))
    : 0;

  return (
    <div className="fixed inset-0 z-2000 flex items-center justify-center bg-black/45 p-4">
      <dialog
        className="w-full max-w-110 rounded-md border border-[#aaa] bg-white p-5 shadow-2xl"
        aria-modal="true"
        aria-labelledby="backend-startup-title"
        aria-describedby="backend-startup-message"
      >
        <div className="mb-4 flex items-center gap-3">
          {!isFailed && !isReady && (
            <span
              className="h-5 w-5 shrink-0 animate-spin rounded-full border-2 border-[#ccc] border-t-[#333]"
              aria-hidden="true"
            />
          )}
          {isReady && (
            <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-[#dcfce7] text-sm text-[#166534]">
              ✓
            </span>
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
            {tr(
              isFailed
                ? "Backend.Startup.FailedTitle"
                : "Backend.Startup.Title",
              language,
            )}
          </h2>
        </div>

        <p
          id="backend-startup-message"
          className="mb-4 min-h-10 text-sm text-[#444]"
          role="status"
          aria-live="polite"
        >
          {progress.message}
        </p>

        {!isFailed && (
          <ol className="mb-4 space-y-3">
            {STAGES.map((stage, index) => {
              const complete =
                isReady || (activeStage >= 0 && index < activeStage);
              const active = !isReady && !isFailed && index === activeStage;

              const completeStyle =
                "border-[#166534] bg-[#dcfce7] text-[#166534]";
              const activeStyle = "border-[#555] bg-[#f2f2f2] text-[#111]";
              const nonActiveStyle = "border-[#ccc] text-[#888]";

              let style: string = nonActiveStyle;
              if (complete) {
                style = completeStyle;
              } else if (active) {
                style = activeStyle;
              }

              return (
                <li key={stage} className="flex items-center gap-2 text-sm">
                  <span
                    className={[
                      "flex h-5 w-5 shrink-0 items-center justify-center rounded-full border text-xs",
                      style,
                    ].join(" ")}
                  >
                    {complete ? "✓" : index + 1}
                  </span>
                  <span
                    className={
                      active || complete ? "text-[#111]" : "text-[#888]"
                    }
                  >
                    {tr(`Backend.Startup.Stage.${stage}`, language)}
                  </span>
                  {active && (
                    <span className="ml-auto text-xs text-[#666]">
                      {tr("Backend.Startup.InProgress", language)}
                    </span>
                  )}
                </li>
              );
            })}
          </ol>
        )}

        {hasCollectionProgress && (
          <div className="mb-4">
            <div className="mb-1 flex justify-between text-xs text-[#555]">
              <span>{tr("Backend.Startup.CollectionsProgress", language)}</span>
              <span>
                {progress.current} / {progress.total}
              </span>
            </div>
            <progress
              className="h-2 overflow-hidden rounded-full bg-[#e5e5e5]"
              aria-valuemin={0}
              aria-valuemax={progress.total}
              aria-valuenow={Math.min(progress.current, progress.total)}
            >
              <div
                className="h-full rounded-full bg-[#555] transition-[width]"
                style={{ width: `${percentage}%` }}
              />
            </progress>
          </div>
        )}

        {isFailed && (
          <div className="mb-4 rounded-sm border border-[#efb4b4] bg-[#fff4f4] p-3 text-xs text-[#7f1d1d]">
            {progress.error || progress.message}
          </div>
        )}

        {isFailed && (
          <div className="flex justify-end">
            <button
              type="button"
              className="h-8 cursor-pointer rounded-sm border border-[#999] bg-[#f4f4f4] px-4 text-sm text-[#111] hover:bg-[#e8e8e8]"
              onClick={onRetry}
            >
              {tr("Backend.Startup.Retry", language)}
            </button>
          </div>
        )}
      </dialog>
    </div>
  );
}

// ! [AI Note] Секция не_добавлять_в / удалить_из документации

interface BackendStartupModalProps {
  progress: BackendStartupProgress;
  onRetry: () => void;
  language: Language;
}

const STAGES = ["configuration", "collections", "agent"] as const;
