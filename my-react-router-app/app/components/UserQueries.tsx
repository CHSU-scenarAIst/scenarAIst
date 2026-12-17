// ! """СписокПараметров. Компонент управления списком пользовательских запросов."""
// * Перенесено из UserQueries.qml

import { useState, useRef, useEffect } from "react";
import { tr } from "~/translations";

interface QueryField {
    uid: string;
    text: string;
}

interface UserQueriesProps {
    // * Список задач.
    queries: QueryField[];
    // * Добавить новую задачу.
    onAddQuery: (text: string) => void;
    // * Удалить задачу по ID.
    onRemoveByUid: (uid: string) => void;
    // * Обновить текст задачи.
    onUpdateText: (uid: string, text: string) => void;
    // * Удалить последнюю задачу.
    onRemoveLast: () => void;
    // * Сигнал запроса запуска обработки.
    onRunRequested: () => void;
}

// * Счётчик для генерации уникальных ID (перенесено из _idCounter).
let idCounter: number = 0;

// * Генерация уникального ID (перенесено из _newId).
function _newId(): string {
    const now = new Date();
    const pad = (n: number): string => (n < 10 ? "0" : "") + n;
    const date =
        now.getFullYear() +
        "-" +
        pad(now.getMonth() + 1) +
        "-" +
        pad(now.getDate());
    const time =
        pad(now.getHours()) + "-" + pad(now.getMinutes()) + "-" + pad(now.getSeconds());
    const ms = String(now.getMilliseconds()).padStart(3, "0");
    return date + "_" + time + "-" + ms + "-" + (++idCounter);
}

export function UserQueries({
    queries,
    onAddQuery,
    onRemoveByUid,
    onUpdateText,
    onRemoveLast,
    onRunRequested,
}: UserQueriesProps): JSX.Element {
    // * Ссылка на контейнер ListView для автопрокрутки.
    const listRef = useRef<HTMLDivElement>(null);

    // * Автопрокрутка вниз при добавлении новой задачи.
    useEffect(() => {
        if (listRef.current) {
            listRef.current.scrollTop = listRef.current.scrollHeight;
        }
    }, [queries.length]);

    // * Очистить список задач.
    const clear = () => {
        queries.forEach((q) => onRemoveByUid(q.uid));
    };

    return (
        <div className="flex flex-col border border-gray-300 bg-white rounded overflow-hidden">
            {/* * Заголовок секции */}
            <div className="h-[28px] bg-[#f2f2f2] border-b border-gray-300 flex items-center px-2">
                <span className="font-bold text-sm">{tr("Query.Title")}</span>
            </div>

            {/* * Список задач (ListView delegate) */}
            <div ref={listRef} className="flex-1 overflow-auto p-1 space-y-1">
                {queries.map((field) => (
                    <div
                        key={field.uid}
                        className="flex items-center bg-white border border-gray-300 rounded px-1 h-[34px]"
                    >
                        <input
                            type="text"
                            className="flex-1 bg-transparent text-sm px-1 py-0.5 outline-none select-all"
                            value={field.text}
                            onChange={(e) => onUpdateText(field.uid, e.target.value)}
                            placeholder=""
                        />
                        <button
                            className="w-6 h-full text-center text-gray-500 hover:text-red-500 text-sm leading-none"
                            onClick={() => onRemoveByUid(field.uid)}
                            title={tr("Query.Delete.Tip")}
                        >
                            ✕
                        </button>
                    </div>
                ))}
            </div>

            {/* * Кнопки управления */}
            <div className="flex items-center gap-2 p-1 pt-1">
                <button
                    className="px-2 py-0.5 text-sm border border-gray-300 rounded hover:bg-gray-100"
                    onClick={() => onAddQuery("")}
                    title={tr("Query.Add.Tip")}
                >
                    {tr("Query.Add.Text")}
                </button>
                <div className="flex-1" />
                <button
                    className="px-2 py-0.5 text-sm border border-gray-300 rounded hover:bg-gray-100"
                    onClick={onRunRequested}
                    title={tr("Query.Send.Tip")}
                >
                    {tr("Query.Send.Text")}
                </button>
            </div>
        </div>
    );
}
