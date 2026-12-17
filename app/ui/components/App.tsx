// ! ИнтерфейсПользователя. Сборщик пользовательского интерфейса.

import type React from "react";
import { useCallback, useEffect, useRef, useState } from "react";
import { AgentResponse, scrollResponseBy } from "./AgentResponse";
import { BackendStartupModal } from "./BackendStartupModal";
import { HotkeyBar } from "./HotkeyBar";
import { StatusBar } from "./StatusBar";
import { getFirstQuery, type QueryItem, UserQueries } from "./UserQueries";
import { type BackendStartupProgress, useBackend } from "../hooks/useBackend";
import { type Language, tr } from "../translations";

// * Режимы генерации (создать один / создать массово).
const MODES: Record<number, string> = {
  0: "Mode.CreateOne",
  1: "Mode.CreateSome",
};

// * Число доступных режимов работы.
const MODES_LENGTH = Object.keys(MODES).length;

export function App(): React.JSX.Element {
  // * HTTP-клиент для взаимодействия с FastAPI backend.
  const backend = useBackend();

  // * Текущий режим работы программы.
  const [currentMode, setCurrentMode] = useState<number>(0);
  // * Текущий ответ агента.
  const [currentResponse, setCurrentResponse] = useState<string>("");
  // * Список пользовательских запросов.
  const [queries, setQueries] = useState<QueryItem[]>([]);
  // * Состояние этапов запуска backend.
  const [backendReady, setBackendReady] = useState<boolean>(false);
  const [startupAttempt, setStartupAttempt] = useState<number>(0);
  const [backendProgress, setBackendProgress] = useState<BackendStartupProgress>({
    status: "idle",
    stage: "waiting",
    message: "Подключение к backend...",
    current: 0,
    total: 0,
  });

  useEffect(() => {
    let active = true;
    const connection = backend.startBackend((progress) => {
      if (active) {
        setBackendProgress(progress);
      }
    });

    void connection.ready
      .then(() => {
        if (active) {
          setBackendReady(true);
        }
      })
      .catch((error: unknown) => {
        if (active) {
          setBackendProgress({
            status: "failed",
            stage: "failed",
            message: "Не удалось запустить backend.",
            error: error instanceof Error ? error.message : "Неизвестная ошибка",
            current: 0,
            total: 0,
          });
        }
      });

    return () => {
      active = false;
      connection.close();
    };
  }, [backend, startupAttempt]);
  // * Текущий язык интерфейса.
  const [language, setLanguage] = useState<Language>("ru");

  useEffect(() => {
    document.title = tr("Main.Title", language);
  }, [language]);
  // * Признак выполняющегося запроса к backend.
  const [isBusy, setIsBusy] = useState<boolean>(false);
  // * Состояние диалога подтверждения выхода.
  const [showExitDialog, setShowExitDialog] = useState<boolean>(false);

  // * Счётчик для генерации уникальных ID.
  const idCounterRef = useRef<number>(0);
  // * Ссылка на область ответа агента для прокрутки.
  const responseRef = useRef<HTMLTextAreaElement | null>(null);
  // * Ссылка на последнее поле ввода для установки фокуса.
  const lastInputRef = useRef<HTMLInputElement | null>(null);
  // * Ссылка на скрытый элемент выбора файла.
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  // * Создать уникальный ID задачи (замена _newId).
  const makeUid = useCallback((): string => {
    const now = new Date();
    const pad = (value: number): string => (value < 10 ? "0" : "") + value;
    const date = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
    const time = `${pad(now.getHours())}-${pad(now.getMinutes())}-${pad(now.getSeconds())}`;
    const milliseconds = String(now.getMilliseconds()).padStart(3, "0");

    idCounterRef.current += 1;
    return `${date}_${time}-${milliseconds}-${idCounterRef.current}`;
  }, []);

  // * Добавить новую задачу.
  const addQuery = useCallback(
    (text = ""): void => {
      setQueries((current) => [...current, { uid: makeUid(), text }]);
      requestAnimationFrame(() => lastInputRef.current?.focus());
    },
    [makeUid],
  );

  // * Удалить задачу по ID.
  const removeByUid = useCallback((uid: string): void => {
    setQueries((current) => current.filter((query) => query.uid !== uid));
  }, []);

  // * Обновить текст задачи.
  const updateQuery = useCallback((uid: string, text: string): void => {
    setQueries((current) =>
      current.map((query) => (query.uid === uid ? { ...query, text } : query)),
    );
  }, []);

  // * Удалить последнюю задачу.
  const removeLast = useCallback((): void => {
    setQueries((current) =>
      current.length > 0 ? current.slice(0, -1) : current,
    );
  }, []);

  // * Очистить ответ агента и список задач (эквивалент clear).
  const clearAll = useCallback((): void => {
    setCurrentResponse("");
    // * Очистить список задач (замена clear из компонента UserQueries).
    setQueries([]);
  }, []);

  // * Скопировать текст в буфер обмена.
  const copyToClipboard = useCallback(
    async (text: string): Promise<void> => {
      if (!text) return;
      try {
        await backend.copyToClipboard(text);
      } catch {
        console.warn("Clipboard write failed");
      }
    },
    [backend],
  );

  // * Скопировать выделенный фрагмент или весь ответ агента.
  const copyResponseOrSelection = useCallback((): void => {
    const activeElement = document.activeElement;

    if (
      activeElement instanceof HTMLTextAreaElement ||
      activeElement instanceof HTMLInputElement
    ) {
      const start = activeElement.selectionStart ?? 0;
      const end = activeElement.selectionEnd ?? 0;
      if (end > start) {
        void copyToClipboard(activeElement.value.slice(start, end));
        return;
      }
    }

    const selection = window.getSelection()?.toString();
    if (selection) {
      void copyToClipboard(selection);
      return;
    }

    void copyToClipboard(currentResponse);
  }, [copyToClipboard, currentResponse]);

  // * Вставить текст из буфера обмена в поле или создать новую задачу.
  const pasteFromClipboard = useCallback(async (): Promise<void> => {
    try {
      const clipboardText = await backend.clipboardText();
      if (!clipboardText) return;

      const activeElement = document.activeElement;
      if (
        activeElement instanceof HTMLInputElement &&
        activeElement.classList.contains("query-input")
      ) {
        const start =
          activeElement.selectionStart ?? activeElement.value.length;
        const end = activeElement.selectionEnd ?? activeElement.value.length;
        const nextValue =
          activeElement.value.slice(0, start) +
          clipboardText +
          activeElement.value.slice(end);
        const setter = Object.getOwnPropertyDescriptor(
          HTMLInputElement.prototype,
          "value",
        )?.set;
        setter?.call(activeElement, nextValue);
        activeElement.dispatchEvent(new Event("input", { bubbles: true }));
        activeElement.setSelectionRange(
          start + clipboardText.length,
          start + clipboardText.length,
        );
      } else {
        addQuery(clipboardText);
      }
    } catch {
      console.warn("Clipboard read failed");
    }
  }, [addQuery, backend]);

  // * Сохранить текущий ответ как JSON-файл.
  const saveAsJson = useCallback((): void => {
    const blob = new Blob([currentResponse], {
      type: "application/json;charset=utf-8",
    });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `${makeUid()}.json`;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
  }, [currentResponse, makeUid]);

  // * Прокрутить область ответа агента на заданное число пикселей.
  const scrollResponse = useCallback((delta: number): void => {
    scrollResponseBy(responseRef.current, delta);
  }, []);

  // * Отправить одну задачу в FastAPI backend.
  const processSingleQuery = useCallback(
    async (query: QueryItem): Promise<void> => {
      const parsed = backend.readAsCSV(query.text.trim());
      const backRequest = await backend.readAsBackRequest(parsed.task);
      const task = backRequest || parsed.task;
      const response = await backend.createOne(
        query.uid,
        task,
        parsed.minSteps,
        parsed.instruct,
      );

      setQueries((current) => current.filter((item) => item.uid !== query.uid));
      setCurrentResponse(response);
    },
    [backend],
  );

  // * Отправить задачи на обработку.
  const send = useCallback(async (): Promise<void> => {
    if (isBusy) return;

    const targets =
      currentMode === 0
        ? [getFirstQuery(queries)].filter(
            (query): query is QueryItem => query !== null,
          )
        : queries.filter((query) => query.text.trim() !== "");

    if (targets.length === 0) return;

    setIsBusy(true);
    try {
      for (const query of targets) {
        await processSingleQuery(query);
      }
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "Неизвестная ошибка";
      setCurrentResponse(`Не удалось обработать задачу: ${message}`);
    } finally {
      setIsBusy(false);
    }
  }, [currentMode, isBusy, processSingleQuery, queries]);

  // * Загрузить задачи из локального текстового файла.
  const handleLoadFile = useCallback(
    async (event: React.ChangeEvent<HTMLInputElement>): Promise<void> => {
      const file = event.target.files?.[0];
      event.target.value = "";
      if (!file) return;

      const contents = await file.text();
      const lines = contents
        .split(/\r?\n/)
        .map((line) => line.trim())
        .filter((line) => line.length > 0);

      if (lines.length === 0) return;

      const loadedQueries = lines.map((text) => ({
        uid: makeUid(),
        text,
      }));
      setQueries((current) => [...current, ...loadedQueries]);
      setCurrentMode(1);
    },
    [makeUid],
  );

  // * Сменить язык интерфейса.
  const handleLanguageChange = useCallback(
    (event: React.ChangeEvent<HTMLSelectElement>): void => {
      setLanguage(event.target.value as Language);
    },
    [],
  );

  // * Параметры главного окна: исходный размер 1500×700, минимальный 900×500.
  // * Цвет фона окна задаётся в CSS; заголовок документа — по текущему языку.
  return (
    <div className="flex h-screen min-w-[900px] min-h-[500px] flex-col overflow-hidden bg-[#e8e8e8] font-sans text-[13px] text-[#111]">
      <StatusBar
        currentMode={MODES[currentMode]}
        queryCount={queries.length}
        language={language}
      />

      <div className="flex justify-end px-1.5 py-1">
        <select
          className="h-7 cursor-pointer rounded-sm border border-[#b5b5b5] bg-white px-2 py-0.5 text-[13px] text-[#111]"
          value={language}
          onChange={handleLanguageChange}
          aria-label="Language"
        >
          <option value="ru">Русский</option>
          <option value="en">English</option>
        </select>
      </div>

      <div className="flex min-h-0 flex-1 flex-row gap-2 px-1.5">
        <AgentResponse
          answer={currentResponse}
          language={language}
          textareaRef={responseRef}
          onCopyRequested={() => {
            void copyToClipboard(currentResponse);
          }}
        />

        <UserQueries
          queries={queries}
          language={language}
          isBusy={isBusy}
          lastInputRef={lastInputRef}
          onUpdateQuery={updateQuery}
          onRemoveQuery={removeByUid}
          onAddQuery={() => addQuery("")}
          onRunRequested={() => {
            void send();
          }}
        />
      </div>

      <div className="flex justify-end px-1.5 py-1">
        <button
          type="button"
          className="h-7 cursor-pointer rounded-sm border border-[#bdbdbd] bg-[#f6f6f6] px-3 text-[13px] text-[#111] hover:bg-[#e6e6e6] disabled:cursor-wait disabled:opacity-60"
          title={tr("Clear.Tip", language)}
          onClick={clearAll}
        >
          {tr("Clear.Btn", language)}
        </button>
      </div>

      <HotkeyBar
        language={language}
        onSend={() => {
          void send();
        }}
        onPaste={() => {
          void pasteFromClipboard();
        }}
        onMode={() => setCurrentMode((current) => (current + 1) % MODES_LENGTH)}
        onCopy={copyResponseOrSelection}
        onSave={saveAsJson}
        onAdd={() => addQuery("")}
        onDelete={removeLast}
        onLoad={() => fileInputRef.current?.click()}
        onExit={() => setShowExitDialog(true)}
        onScrollUp={() => scrollResponse(-60)}
        onScrollDown={() => scrollResponse(60)}
      />

      <input
        ref={fileInputRef}
        type="file"
        accept=".csv,.txt,text/csv,text/plain"
        hidden
        onChange={(event) => {
          void handleLoadFile(event);
        }}
      />

      {!backendReady && (
        <BackendStartupModal
          progress={backendProgress}
          language={language}
          onRetry={() => {
            setBackendProgress({
              status: "idle",
              stage: "waiting",
              message: "Повторное подключение к backend...",
              current: 0,
              total: 0,
            });
            setStartupAttempt((attempt) => attempt + 1);
          }}
        />
      )}

      {showExitDialog && (
        <dialog
          className="fixed inset-0 z-[1000] flex items-center justify-center bg-black/35"
          aria-modal="true"
        >
          <div className="min-w-80 rounded-sm border border-[#999] bg-[#f2f2f2] p-4 shadow-xl">
            <div className="mb-4 text-sm font-semibold text-[#111]">
              {tr("Exit.Question", language)}
            </div>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                className="h-7 cursor-pointer rounded-sm border border-[#bdbdbd] bg-[#f6f6f6] px-3 text-[13px] text-[#111] hover:bg-[#e6e6e6] disabled:cursor-wait disabled:opacity-60"
                onClick={() => {
                  clearAll();
                  setShowExitDialog(false);
                  window.close();
                }}
              >
                {tr("Dialog.Yes", language)}
              </button>
              <button
                type="button"
                className="h-7 cursor-pointer rounded-sm border border-[#bdbdbd] bg-[#f6f6f6] px-3 text-[13px] text-[#111] hover:bg-[#e6e6e6] disabled:cursor-wait disabled:opacity-60"
                autoFocus
                onClick={() => setShowExitDialog(false)}
              >
                {tr("Dialog.No", language)}
              </button>
            </div>
          </div>
        </dialog>
      )}
    </div>
  );
}
