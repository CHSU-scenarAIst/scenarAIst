// ! """СтрокаСтатуса. Компонент отображения строки состояния работы приложения."""
// * Перенесено из StatusBar.qml

import type React from "react";
import { type Language, tr } from "~/translations";

interface StatusBarProps {
  // * Текущий режим работы программы.
  currentMode: string;
  // * Текущее число запросов.
  queryCount: number;
  // * Текущий язык интерфейса.
  language: Language;
}

// * Отображать режим работы и количество задач.
export function StatusBar({
  currentMode,
  queryCount,
  language,
}: StatusBarProps): React.JSX.Element {
  // * Сформировать текст строки состояния.
  const modeText = `${tr("Hotkeys.Mode", language)}: ${tr(currentMode, language)}`;
  const queryText = `${tr("Query.Count", language)}: ${queryCount}`;
  const text = `${modeText}   |   ${queryText}`;

  return (
    <div className="flex h-[30px] min-h-[30px] items-center overflow-hidden whitespace-nowrap bg-black px-2 text-[13px] text-white" role="status">
      <span className="truncate">{text}</span>
    </div>
  );
}
