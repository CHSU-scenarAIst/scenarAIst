// ! """СтрокаСтатуса. Компонент отображения строки состояния работы приложения."""
// TODO Компонент готов, упростить стили.

import type React from "react";
import { type Language, tr } from "../i18n/i18n-helper";

// * Отображает состояние приложения.
export function StatusBar({
  // * Текущий режим работы программы.
  currentMode,
  // * Текущее число запросов.
  queryCount,
  // ! [AI Note] Не_добавлять_в / удалить_из документации `language`
  language,
}: Readonly<StatusBarProps>): React.JSX.Element {
  const modeText = `${tr("Hotkeys.Mode", language)}: ${tr(currentMode, language)}`;
  const queryText = `${tr("Query.Count", language)}: ${queryCount}`;
  const text = `${modeText}   |   ${queryText}`;

  return (
    <output className="flex h-7.5 min-h-7.5 items-center overflow-hidden whitespace-nowrap bg-black px-2 text-[13px] text-white">
      <span className="truncate">{text}</span>
    </output>
  );
}

// ! [AI Note] Секция не_добавлять_в / удалить_из документации

interface StatusBarProps {
  currentMode: string;
  queryCount: number;
  language: Language;
}
