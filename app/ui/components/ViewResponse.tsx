// ! """ОтветАгента. Компонент отображения ответов модели ИИ."""
// ? Готово

import type React from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { useI18n } from "../i18n/i18n-helper";

// * ШагСценария. Атомарная единица Сценария.
interface Step {
  id: string;
  order: number;
  actor: string;
  target: string;
  action: string;
}

// * Сценарий. Структура итогового Сценария.
interface AgentResponse {
  task: string;
  answer: string;
  steps: Step[];
  sources: {
    id: string;
    source: string;
    content: string;
  }[];
}

export function ViewResponse({
  // * Исходный ответ обработчика пользовательского интерфейса.
  answer,
  // ! [AI Note] Не_добавлять_в / удалить_из diagrammy `responseRef`, `onCopyRequested`
  responseRef,
  onCopyRequested,
}: Readonly<ViewResponseProps>): React.JSX.Element {
  const { t } = useI18n();
  const response = parseResponse(answer);

  return (
    <section className="flex min-h-0 min-w-0 flex-1 flex-col">
      <div className="flex h-7 min-h-7 items-center justify-between border border-[#ccc] bg-[#f2f2f2] pl-2 pr-1">
        <span className="text-sm font-bold text-[#111]">
          {t("Response.Title")}
        </span>
        <button
          type="button"
          className="cursor-pointer rounded-sm border border-transparent bg-transparent px-1.5 py-0.5 text-sm leading-tight text-[#222] hover:border-[#bdbdbd] hover:bg-[#e0e0e0]"
          onClick={onCopyRequested}
          title={t("Query.Copy.Tip")}
        >
          {t("Query.Copy.Text")}
        </button>
      </div>

      <div
        ref={responseRef}
        className="min-h-0 w-full flex-1 overflow-y-auto border border-t-0 border-[#ccc] bg-white p-3 outline-none [&_a]:text-blue-700 [&_a]:underline [&_blockquote]:border-l-2 [&_blockquote]:border-[#bdbdbd] [&_blockquote]:pl-3 [&_blockquote]:text-[#444] [&_h1]:text-lg [&_h1]:font-bold [&_h2]:text-base [&_h2]:font-bold [&_h3]:text-sm [&_h3]:font-semibold [&_h4]:text-sm [&_h4]:font-semibold [&_h5]:text-sm [&_h5]:font-semibold [&_h6]:text-sm [&_h6]:font-semibold [&_hr]:border-[#d5d5d5] [&_ol]:list-decimal [&_ol]:pl-6 [&_ul]:list-disc [&_ul]:pl-6 [&_pre]:overflow-x-auto [&_pre]:rounded-sm [&_pre]:bg-[#f3f3f3] [&_pre]:p-3 [&_pre]:font-mono [&_pre]:text-[12px] [&_code]:rounded-sm [&_code]:bg-[#f1f1f1] [&_code]:px-1 [&_code]:py-0.5 [&_code]:font-mono [&_code]:text-[12px] [&_pre_code]:bg-transparent [&_pre_code]:px-0 [&_pre_code]:py-0 [&_table]:w-full [&_table]:border-collapse [&_th]:border [&_th]:border-[#ccc] [&_th]:bg-[#f2f2f2] [&_th]:px-2 [&_th]:py-1 [&_td]:border [&_td]:border-[#ccc] [&_td]:px-2 [&_td]:py-1 [&_td]:align-top"
        role="region"
        tabIndex={0}
        aria-label={t("Response.Title")}
      >
        {response ? (
          <div className="space-y-4">
            {response.task ? (
              <details className="rounded-sm border border-[#ddd] px-2 py-1.5">
                <summary className="cursor-pointer font-semibold">
                  {t("Response.Task")}
                </summary>
                <div className="pt-2">
                  <Markdown remarkPlugins={[remarkGfm]}>
                    {response.task}
                  </Markdown>
                </div>
              </details>
            ) : null}

            {response.answer.trim() ? (
              <section className="space-y-2">
                <h2 className="text-sm font-bold">{t("Response.Answer")}</h2>
                <Markdown remarkPlugins={[remarkGfm]}>
                  {response.answer}
                </Markdown>
              </section>
            ) : null}

            {response.steps.length > 0 ? (
              <section className="space-y-2">
                <h2 className="text-sm font-bold">{t("Response.Scenario")}</h2>
                <ol className="list-decimal space-y-3 pl-6">
                  {response.steps.map((step) => (
                    <li key={step.id} value={step.order} className="pl-1">
                      <dl className="space-y-1">
                        {step.actor ? (
                          <div>
                            <dt className="inline font-semibold">
                              {t("Response.Actor")}:{" "}
                            </dt>
                            <dd className="inline">{step.actor}</dd>
                          </div>
                        ) : null}
                        {step.target ? (
                          <div>
                            <dt className="inline font-semibold">
                              {t("Response.Target")}:{" "}
                            </dt>
                            <dd className="inline">{step.target}</dd>
                          </div>
                        ) : null}
                      </dl>
                      {step.action ? (
                        <div className="mt-1">
                          <Markdown remarkPlugins={[remarkGfm]}>
                            {step.action}
                          </Markdown>
                        </div>
                      ) : null}
                    </li>
                  ))}
                </ol>
              </section>
            ) : null}

            {response.sources.length > 0 ? (
              <section className="space-y-2">
                <h2 className="text-sm font-bold">{t("Response.Sources")}</h2>
                <div className="space-y-2">
                  {response.sources.map((source) => (
                    <details
                      key={source.id}
                      className="rounded-sm border border-[#ddd] px-2 py-1.5"
                    >
                      <summary className="cursor-pointer break-all font-medium">
                        {source.source || source.id}
                      </summary>
                      {source.content ? (
                        <div className="pt-2">
                          <Markdown remarkPlugins={[remarkGfm]}>
                            {source.content}
                          </Markdown>
                        </div>
                      ) : null}
                    </details>
                  ))}
                </div>
              </section>
            ) : null}

            {!response.answer.trim() &&
            response.steps.length === 0 &&
            response.sources.length === 0 ? (
              <p className="text-[#666]">{t("Response.Empty")}</p>
            ) : null}
          </div>
        ) : answer.trim() ? (
          <Markdown remarkPlugins={[remarkGfm]}>{answer}</Markdown>
        ) : (
          <p className="text-[#666]">{t("Response.Empty")}</p>
        )}
      </div>
    </section>
  );
}

// ! [AI Note] Секция не_добавлять_в / удалить_из diagrammy

interface ViewResponseProps {
  answer: string;
  onCopyRequested: () => void;
  responseRef: React.RefObject<HTMLDivElement | null>;
}

export function scrollResponseBy(
  element: HTMLDivElement | null,
  delta: number,
): void {
  if (!element) return;

  const maximumScroll = element.scrollHeight - element.clientHeight;
  element.scrollTop = Math.max(
    0,
    Math.min(maximumScroll, element.scrollTop + delta),
  );
}

function parseResponse(value: string): AgentResponse | null {
  try {
    const parsed: unknown = JSON.parse(value);
    if (!isRecord(parsed)) return null;

    const hasResponseShape =
      typeof parsed.answer === "string" ||
      Array.isArray(parsed.steps) ||
      isRecord(parsed.sources);
    if (!hasResponseShape) return null;

    const steps = Array.isArray(parsed.steps)
      ? parsed.steps.flatMap((step, index): Step[] => {
          if (!isRecord(step)) return [];
          return [
            {
              id: typeof step.id === "string" ? step.id : "step-" + index,
              order: typeof step.order === "number" ? step.order : index + 1,
              actor: readString(step.actor),
              target: readString(step.target),
              action: readString(step.action),
            },
          ];
        })
      : [];

    const sources = isRecord(parsed.sources)
      ? Object.entries(parsed.sources).flatMap(
          ([id, source]): {
            id: string;
            source: string;
            content: string;
          }[] => {
            if (!isRecord(source)) return [];
            return [
              {
                id,
                source: readString(source.source),
                content: readString(source.content),
              },
            ];
          },
        )
      : [];

    return {
      task: readString(parsed.task),
      answer: readString(parsed.answer),
      steps,
      sources,
    };
  } catch {
    return null;
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function readString(value: unknown): string {
  return typeof value === "string" ? value : "";
}
