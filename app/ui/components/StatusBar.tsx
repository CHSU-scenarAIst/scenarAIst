// ! """СтрокаСтатуса. Компонент отображения строки состояния работы приложения."""
// TODO Компонент готов, упростить стили.

import type React from "react";
import { useI18n, type TranslationKey } from "../i18n/i18n-helper";

// * Отображает состояние приложения.
export function StatusBar({
  // * Текущий режим работы программы.
  currentMode,
  // * Текущее число запросов.
  queryCount,
}: Readonly<StatusBarProps>): React.JSX.Element {
  const { t } = useI18n();
  const modeText = `${t("Hotkeys.Mode")}: ${t(currentMode)}`;
  const queryText = `${t("Query.Count")}: ${queryCount}`;
  const text = `${modeText}   |   ${queryText}`;

  return (
    <output className="flex h-7.5 min-h-7.5 items-center overflow-hidden whitespace-nowrap bg-black px-2 text-[13px] text-white">
      <span className="truncate">{text}</span>
    </output>
  );
}

// ! [AI Note] Секция не_добавлять_в / удалить_из документации

interface StatusBarProps {
  currentMode: TranslationKey;
  queryCount: number;

}
