// ! """СтрокаСтатуса. Компонент отображения строки состояния работы приложения."""
// * Перенесено из StatusBar.qml

import { tr } from "~/translations";

interface StatusBarProps {
    // * Текущий режим работы программы.
    currentMode: string;
    // * Текущее число запросов.
    queryCount: number;
}

export function StatusBar({ currentMode, queryCount }: StatusBarProps): JSX.Element {
    // * Сформировать текст строки состояния.
    const modeText = `${tr("Hotkeys.Mode")}: ${currentMode}`;
    const queryText = `${tr("Query.Count")}: ${queryCount}`;
    const text = `${modeText}   |   ${queryText}`;

    return (
        <div
            className="h-[30px] bg-black text-white flex items-center px-2 text-sm select-none"
            style={{ fontFamily: "ui-sans-serif, system-ui, sans-serif" }}
        >
            <span className="truncate">{text}</span>
        </div>
    );
}
