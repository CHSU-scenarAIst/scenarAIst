// ! СписокПараметров. Компонент управления списком пользовательских запросов.
// TODO Компонент готов, упростить стили.

import type React from "react";
import { useEffect, useRef } from "react";
import { type Language, tr } from "../i18n/i18n-helper";

export function UserQueries({
  // * Список пользовательских задач.
  queries,
  // * Обработчик добавления новой задачи.
  onAddQuery,
  // * Обработчик удаления задачи по ID.
  onRemoveQuery,
  // * Обработчик изменения текста задачи.
  onUpdateQuery,
  // * Сигнал запроса запуска обработки.
  onRunRequested,
  // ! [AI Note] Не_добавлять_в / удалить_из документации `language`, `lastInputRef`, `isBusy`
  language,
  lastInputRef,
  isBusy,
}: Readonly<UserQueriesProps>): React.JSX.Element {
  // * Ссылка на контейнер списка для автоматической прокрутки.
  const listRef = useRef<HTMLDivElement | null>(null);
  // * Признак автоматического фокуса последнего поля.
  const autofocusLastRef = useRef<boolean>(false);
  // * Текущее число задач.
  const queryCount = getQueryCount(queries);

  useEffect(() => {
    if (!listRef.current) return;

    listRef.current.scrollTop = listRef.current.scrollHeight;
    if (autofocusLastRef.current && lastInputRef.current) {
      lastInputRef.current.focus();
      lastInputRef.current.setSelectionRange(
        lastInputRef.current.value.length,
        lastInputRef.current.value.length,
      );
    }
    autofocusLastRef.current = true;
  }, [queryCount, lastInputRef]);

  return (
    <section className="flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden rounded-sm border border-[#ccc] bg-white">
      <div className="flex h-7 min-h-7 items-center justify-between border-b border-[#ccc] bg-[#f2f2f2] px-2">
        <span className="text-sm font-bold text-[#111]">
          {tr("Query.Title", language)}
        </span>
        <span className="tabular-nums text-[#555]">{queryCount}</span>
      </div>

      <div
        ref={listRef}
        className="flex min-h-0 flex-1 flex-col gap-1 overflow-y-auto p-1"
      >
        {queries.map((query, index) => (
          <div
            key={query.uid}
            className="flex h-8.5 min-h-8.5 items-center gap-0.5 rounded-sm border border-[#ccc] bg-white px-1"
          >
            <input
              ref={index === queries.length - 1 ? lastInputRef : null}
              type="text"
              className="h-6.5 min-w-0 flex-1 border-0 bg-transparent px-1 text-[13px] text-[#111] outline-none"
              value={query.text}
              onChange={(event) => onUpdateQuery(query.uid, event.target.value)}
              disabled={isBusy}
              aria-label={`Query ${index + 1}`}
            />
            <button
              type="button"
              className="flex h-6.5 w-6.5 cursor-pointer items-center justify-center rounded-sm border-0 bg-transparent text-[#333] hover:bg-[#ececec] disabled:cursor-wait disabled:opacity-60"
              onClick={() => onRemoveQuery(query.uid)}
              title={tr("Query.Delete.Tip", language)}
              disabled={isBusy}
            >
              ✕
            </button>
          </div>
        ))}
      </div>

      <div className="mt-1 flex items-center justify-between gap-2 p-1">
        <button
          type="button"
          className="h-7 cursor-pointer rounded-sm border border-[#bdbdbd] bg-[#f6f6f6] px-3 text-[13px] text-[#111] hover:bg-[#e6e6e6] disabled:cursor-wait disabled:opacity-60"
          onClick={onAddQuery}
          title={tr("Query.Add.Tip", language)}
          disabled={isBusy}
        >
          {tr("Query.Add.Text", language)}
        </button>
        <button
          type="button"
          className="h-7 cursor-pointer rounded-sm border border-[#bdbdbd] bg-[#f6f6f6] px-3 text-[13px] text-[#111] hover:bg-[#e6e6e6] disabled:cursor-wait disabled:opacity-60"
          onClick={onRunRequested}
          title={tr("Query.Send.Tip", language)}
          disabled={isBusy || queryCount === 0}
        >
          {isBusy ? "…" : tr("Query.Send.Text", language)}
        </button>
      </div>
    </section>
  );
}

// * Число задач в списке.
export function getQueryCount(queries: QueryItem[]): number {
  return queries.length;
}

// * Получить задачу по индексу.
export function getQuery(
  queries: QueryItem[],
  index: number,
): QueryItem | null {
  if (index < 0 || index >= queries.length) return null;
  return copyQuery(queries[index]);
}

// * Получить первую непустую задачу.
export function getFirstQuery(queries: QueryItem[]): QueryItem | null {
  for (let index = 0; index < queries.length; index += 1) {
    const query = getQuery(queries, index);
    if (query && query.text.trim() !== "") {
      if (query.uid !== "") return query;
      console.warn("Для задачи не задан идентификатор:", index);
    }
  }

  return null;
}

// ! [AI Note] Секция не_добавлять_в / удалить_из документации

interface UserQueriesProps {
  queries: QueryItem[];
  onAddQuery: () => void;
  onRemoveQuery: (uid: string) => void;
  onUpdateQuery: (uid: string, text: string) => void;
  onRunRequested: () => void;
  language: Language;
  lastInputRef: React.RefObject<HTMLInputElement | null>;
  isBusy: boolean;
}

export interface QueryItem {
  uid: string;
  text: string;
}

function copyQuery(query: QueryItem): QueryItem {
  if (!query) {
    return { uid: "", text: "" };
  }

  return {
    uid: String(query.uid ?? "").trim(),
    text: String(query.text ?? "").trim(),
  };
}
