// ! """ОтветАгента. Компонент отображения ответов агента-Сценариста."""
// * Перенесено из AgentResponse.qml

import type React from "react";
import { type Language, tr } from "~/translations";

interface AgentResponseProps {
  // * Ответ агента.
  answer: string;
  // * Текущий язык интерфейса.
  language: Language;
  // * Ссылка на текстовую область ответа для прокрутки.
  textareaRef: React.RefObject<HTMLTextAreaElement | null>;
  // ! [AI Note] Секция не_добавлять_в / удалить_из документации
  // * Обработчик запроса копирования ответа.
  onCopyRequested: () => void;
}

// * Отображать ответ агента и предоставлять управление его содержимым.
export function AgentResponse({
  answer,
  language,
  textareaRef,
  onCopyRequested,
}: AgentResponseProps): React.JSX.Element {
  return (
    <section className="flex min-h-0 min-w-0 flex-1 flex-col">
      <div className="flex h-7 min-h-7 items-center justify-between border border-[#ccc] bg-[#f2f2f2] pl-2 pr-1">
        <span className="text-sm font-bold text-[#111]">{tr("Response.Title", language)}</span>
        <button
          type="button"
          className="cursor-pointer rounded-sm border border-transparent bg-transparent px-1.5 py-0.5 text-sm leading-tight text-[#222] hover:border-[#bdbdbd] hover:bg-[#e0e0e0]"
          onClick={onCopyRequested}
          title={tr("Query.Copy.Tip", language)}
        >
          {tr("Query.Copy.Text", language)}
        </button>
      </div>

      <textarea
        ref={textareaRef}
        className="min-h-0 w-full flex-1 resize-none border border-t-0 border-[#ccc] bg-white p-2 font-mono text-[13px] leading-[1.45] text-[#111] outline-none"
        value={answer}
        readOnly
        wrap="soft"
        aria-label={tr("Response.Title", language)}
      />
    </section>
  );
}

// ! [AI Note] Секция не_добавлять_в / удалить_из документации
// * Прокрутить область ответа с ограничением по её границам (замена scrollBy).
export function scrollResponseBy(
  element: HTMLTextAreaElement | null,
  delta: number,
): void {
  if (!element) return;

  const maximumScroll = element.scrollHeight - element.clientHeight;
  element.scrollTop = Math.max(
    0,
    Math.min(maximumScroll, element.scrollTop + delta),
  );
}
