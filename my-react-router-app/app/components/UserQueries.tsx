// ! СписокПараметров. Компонент управления списком пользовательских запросов.
// * Перенесено из UserQueries.qml

import type React from "react";
import { useEffect, useRef } from "react";
import { type Language, tr } from "~/translations";

export interface QueryItem {
  uid: string;
  text: string;
}

interface UserQueriesProps {
  // * Список пользовательских задач.
  queries: QueryItem[];
  // * Текущий язык интерфейса.
  language: Language;
  // * Признак выполняющейся обработки.
  isBusy: boolean;
  // * Ссылка на последнее поле ввода для установки фокуса.
  lastInputRef: React.RefObject<HTMLInputElement | null>;
  // * Обработчик добавления новой задачи.
  onAddQuery: () => void;
  // * Обработчик удаления задачи по ID.
  onRemoveQuery: (uid: string) => void;
  // * Обработчик изменения текста задачи.
  onUpdateQuery: (uid: string, text: string) => void;
  // ! [AI Note] Секция не_добавлять_в / удалить_из документации
  // * Сигнал запроса запуска обработки.
  onRunRequested: () => void;
}

// * Число задач в списке (эквивалент queryCount).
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
// * Создать копию задачи с нормализованными полями (эквивалент _copy).
function copyQuery(query: QueryItem | undefined): QueryItem {
  if (!query) {
    return { uid: "", text: "" };
  }

  return {
    uid: String(query.uid ?? "").trim(),
    text: String(query.text ?? "").trim(),
  };
}

export function UserQueries({
  queries,
  language,
  isBusy,
  lastInputRef,
  onAddQuery,
  onRemoveQuery,
  onUpdateQuery,
  onRunRequested,
}: UserQueriesProps): React.JSX.Element {
  // * Ссылка на контейнер списка для автоматической прокрутки.
  const listRef = useRef<HTMLDivElement | null>(null);
  // * Признак автоматического фокуса последнего поля (эквивалент _autofocusLast).
  const autofocusLastRef = useRef<boolean>(false);
  // * Текущее число задач.
  const queryCount = getQueryCount(queries);

  // * Переместить список к последней задаче и установить на неё курсор (эквивалент _setCursor).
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
        <span className="text-sm font-bold text-[#111]">{tr("Query.Title", language)}</span>
        <span className="tabular-nums text-[#555]">{queryCount}</span>
      </div>

      <div ref={listRef} className="flex min-h-0 flex-1 flex-col gap-1 overflow-y-auto p-1">
        {queries.map((query, index) => (
          <div key={query.uid} className="flex h-[34px] min-h-[34px] items-center gap-0.5 rounded-sm border border-[#ccc] bg-white px-1">
            <input
              ref={index === queries.length - 1 ? lastInputRef : null}
              type="text"
              className="h-[26px] min-w-0 flex-1 border-0 bg-transparent px-1 text-[13px] text-[#111] outline-none"
              value={query.text}
              onChange={(event) =>
                onUpdateQuery(query.uid, event.target.value)
              }
              disabled={isBusy}
              aria-label={`Query ${index + 1}`}
            />
            <button
              type="button"
              className="flex h-[26px] w-[26px] cursor-pointer items-center justify-center rounded-sm border-0 bg-transparent text-[#333] hover:bg-[#ececec] disabled:cursor-wait disabled:opacity-60"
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
