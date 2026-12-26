// ! СписокПараметров. Компонент управления списком пользовательских запросов.
// ? Готово

import type React from "react";
import { useEffect, useRef } from "react";
import { useI18n } from "../i18n/i18n-helper";

export function UserQueries({
  // * Список пользовательских задач.
  tasks,
  // * Обработчик добавления новой задачи.
  onAddTask,
  // * Обработчик удаления задачи по ID.
  onRemoveTask,
  // * Обработчик изменения текста задачи.
  onUpdateTask,
  // * Сигнал запроса запуска обработки.
  onRunRequested,
  // ! [AI Note] Не_добавлять_в / удалить_из diagrammy `lastInputRef`, `isBusy`
  lastInputRef,
  isBusy,
}: Readonly<UserQueriesProps>): React.JSX.Element {
  const { t } = useI18n();
  // * Ссылка на контейнер списка для автоматической прокрутки.
  const listRef = useRef<HTMLDivElement | null>(null);
  // * Признак автоматического фокуса последнего поля.
  const autofocusLastRef = useRef<boolean>(false);
  // * Текущее число задач.
  const queryCount = getTaskCount(tasks);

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
          {t("Query.Title")}
        </span>
        <span className="tabular-nums text-[#555]">{queryCount}</span>
      </div>

      <div
        ref={listRef}
        className="flex min-h-0 flex-1 flex-col gap-1 overflow-y-auto p-1"
      >
        {tasks.map((query, index) => (
          <div
            key={query.uid}
            className="flex h-8.5 min-h-8.5 items-center gap-0.5 rounded-sm border border-[#ccc] bg-white px-1"
          >
            <input
              ref={index === tasks.length - 1 ? lastInputRef : null}
              type="text"
              className="query-input h-6.5 min-w-0 flex-1 border-0 bg-transparent px-1 text-[13px] text-[#111] outline-none"
              value={query.text}
              onChange={(event) => onUpdateTask(query.uid, event.target.value)}
              aria-label={t("Query.FieldLabel", { index: index + 1 })}
            />
            <button
              type="button"
              className="flex h-6.5 w-6.5 cursor-pointer items-center justify-center rounded-sm border-0 bg-transparent text-[#333] hover:bg-[#ececec] disabled:cursor-wait disabled:opacity-60"
              onClick={() => onRemoveTask(query.uid)}
              title={t("Query.Delete.Tip")}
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
          onClick={onAddTask}
          title={t("Query.Add.Tip")}
        >
          {t("Query.Add.Text")}
        </button>
        <button
          type="button"
          className="h-7 cursor-pointer rounded-sm border border-[#bdbdbd] bg-[#f6f6f6] px-3 text-[13px] text-[#111] hover:bg-[#e6e6e6] disabled:cursor-wait disabled:opacity-60"
          onClick={onRunRequested}
          title={t("Query.Send.Tip")}
          disabled={isBusy || queryCount === 0}
        >
          {isBusy ? "…" : t("Query.Send.Text")}
        </button>
      </div>
    </section>
  );
}

// * Получить первую непустую задачу.
export function getFirst(queries: TaskItem[]): TaskItem | null {
  for (let index = 0; index < queries.length; index += 1) {
    const query = getQuery(queries, index);
    if (query && query.text.trim() !== "") {
      if (query.uid !== "") return query;
      console.warn("Для задачи не задан идентификатор:", index);
    }
  }

  return null;
}

// ! [AI Note] Секция не_добавлять_в / удалить_из diagrammy

export interface TaskItem {
  uid: string;
  text: string;
}

interface UserQueriesProps {
  tasks: TaskItem[];
  onAddTask: () => void;
  onRemoveTask: (uid: string) => void;
  onUpdateTask: (uid: string, text: string) => void;
  onRunRequested: () => void;
  lastInputRef: React.RefObject<HTMLInputElement | null>;
  isBusy: boolean;
}

// * Получить задачу по индексу.
function getQuery(tasks: TaskItem[], index: number): TaskItem | null {
  if (index < 0 || index >= tasks.length) return null;

  const task = tasks[index];

  if (!task) {
    return { uid: "", text: "" };
  }

  return {
    uid: String(task.uid ?? "").trim(),
    text: String(task.text ?? "").trim(),
  };
}

// * Число задач в списке.
function getTaskCount(queries: TaskItem[]): number {
  return queries.length;
}
