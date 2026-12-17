// ! """СтрокаСтатуса. Компонент отображения строки состояния работы приложения."""

import type React from "react";
import { type Language, tr } from "../translations";

interface StatusBarProps {
  // * Текущий режим работы программы.
  currentMode: string;
  // * Текущее число запросов.
  queryCount: number;
  // ! [AI Note] Секция не_добавлять_в / удалить_из документации
  language: Language;
}

// * Отображает состояние приложения.
export function StatusBar({
  currentMode,
  queryCount,
  language,
}: Readonly<StatusBarProps>): React.JSX.Element {
  const modeText = `${tr("Hotkeys.Mode", language)}: ${tr(currentMode, language)}`;
  const queryText = `${tr("Query.Count", language)}: ${queryCount}`;
  const text = `${modeText}   |   ${queryText}`;

  return (
    <output className="flex h-[30px] min-h-[30px] items-center overflow-hidden whitespace-nowrap bg-black px-2 text-[13px] text-white">
      <span className="truncate">{text}</span>
    </output>
  );
}
