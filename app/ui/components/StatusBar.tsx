// ! """СтрокаСтатуса. Компонент отображения строки состояния работы приложения."""
// TODO проверить

import type React from "react";
import { useI18n, type TranslationKey } from "../i18n/i18n-helper";

export function StatusBar({
  currentMode,
  countTasks: queryCount,
  currentTask,
  progress,
}: Readonly<StatusBarProps>): React.JSX.Element {
  const { t } = useI18n();
  const parts = [
    `${t("Hotkeys.Mode")}: ${t(currentMode)}`,
    `${t("Query.Count")}: ${queryCount}`,
  ];
  if (progress && progress.total > 0) {
    parts.push(
      t("Status.Progress", {
        done: progress.done,
        total: progress.total,
      }),
    );
  }
  if (currentTask) {
    parts.push(`${t("Status.Task")}: ${currentTask}`);
  }
  const text = parts.join("   |   ");

  return (
    <output
      className="flex h-7.5 min-h-7.5 w-full min-w-0 items-center overflow-hidden whitespace-nowrap bg-black px-2 text-[13px] text-white"
      title={text}
    >
      <span className="min-w-0 truncate">{text}</span>
    </output>
  );
}

// ! [AI Note] Секция не_добавлять_в / удалить_из diagrammy

export interface StatusProgress {
  done: number;
  total: number;
}

interface StatusBarProps {
  currentMode: TranslationKey;
  countTasks: number;
  currentTask?: string;
  progress?: StatusProgress;
}
