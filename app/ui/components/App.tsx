// ! ИнтерфейсПользователя. Сборщик пользовательского интерфейса.

import type React from "react";
import { useCallback, useEffect, useRef, useState } from "react";
import { ViewResponse, scrollResponseBy } from "./ViewResponse";
import { BackendStartupModal } from "./BackendStartupModal";
import { HotkeyBar } from "./HotkeyBar";
import { StatusBar } from "./StatusBar";
import { getFirstQuery, type QueryItem, UserQueries } from "./UserQueries";
import {
  type BackendStartupConnection,
  type BackendStartupProgress,
  useBackend,
} from "../hooks/useBackend";
import {
  I18nProvider,
  useI18n,
  type Language,
  type TranslationKey,
} from "../i18n/i18n-helper";
import {
  readLinesFromFile,
  readScenario,
  saveScenarioFile,
} from "../services/scenarioFiles";

export function App(): React.JSX.Element {
  return (
    <I18nProvider>
      <AppContent />
    </I18nProvider>
  );
}

function AppContent(): React.JSX.Element {
  const { language, setLanguage, t } = useI18n();
  // * HTTP-клиент для взаимодействия с FastAPI backend.
  const backend = useBackend();

  // * Текущий режим работы программы.
  const [currentMode, setCurrentMode] = useState<number>(0);
  // * Текущий ответ агента.
  const [currentResponse, setCurrentResponse] = useState<string>("");
  const [scenarioName, setScenarioName] = useState<string | null>(null);
  // * Список пользовательских запросов.
  const [queries, setQueries] = useState<QueryItem[]>([]);
  // * Состояние подключения и запуска backend.
  const [backendReady, setBackendReady] = useState<boolean>(false);
  const [backendProgress, setBackendProgress] =
    useState<BackendStartupProgress>(() => ({
      status: "idle",
      message: t("Backend.Startup.Waiting"),
    }));

  const backendConnectionRef = useRef<BackendStartupConnection | null>(null);

  useEffect(() => {
    let active = true;
    const connection = backend.startBackend((progress) => {
      if (active) {
        setBackendProgress(progress);
      }
    });
    backendConnectionRef.current = connection;

    void connection.ready.then(() => {
      if (active) {
        setBackendReady(true);
      }
    });

    return () => {
      active = false;
      connection.close();
      if (backendConnectionRef.current === connection) {
        backendConnectionRef.current = null;
      }
    };
  }, [backend]);
  useEffect(() => {
    document.title = t("Main.Title");
    document.documentElement.lang = language;
  }, [language, t]);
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
    setScenarioName(null);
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
  const saveAsJson = useCallback(async (): Promise<void> => {
    if (!currentResponse.trim()) return;

    try {
      await saveScenarioFile(currentResponse, scenarioName ?? makeUid());
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      const details = error instanceof Error ? error.message : String(error);
      window.alert(t("Scenario.Save.Failed") + ": " + details);
    }
  }, [currentResponse, makeUid, scenarioName, t]);

  // * Прокрутить область ответа агента на заданное число пикселей.
  const scrollResponse = useCallback((delta: number): void => {
    scrollResponseBy(responseRef.current, delta);
  }, []);

  // * Отправить одну задачу в FastAPI backend.
  const processSingleQuery = useCallback(
    async (query: QueryItem): Promise<{ uid: string; response: string }> => {
      const parsed = backend.readAsCSV(query.text.trim());
      const response = await backend.createOne(
        query.uid,
        parsed.task,
        parsed.minSteps,
        parsed.instruct,
      );

      return { uid: query.uid, response };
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
      const results = await Promise.allSettled(targets.map(processSingleQuery));
      const completed = results.flatMap((result) =>
        result.status === "fulfilled" ? [result.value] : [],
      );

      if (completed.length > 0) {
        const completedIds = new Set(completed.map((item) => item.uid));
        setQueries((current) =>
          current.filter((query) => !completedIds.has(query.uid)),
        );
        setScenarioName(null);
      }

      if (completed.length > 0) {
        setCurrentResponse(completed[completed.length - 1].response);
      }

      const failed = results.find((result) => result.status === "rejected");
      if (failed?.status === "rejected") {
        const message =
          failed.reason instanceof Error
            ? failed.reason.message
            : "Неизвестная ошибка";
        setCurrentResponse(
          (current) =>
            (completed.length > 0 ? current + "\n\n" : "") +
            "Не удалось обработать одну из задач: " +
            message,
        );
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

      try {
        if (file.name.toLowerCase().endsWith(".json")) {
          setCurrentResponse(await readScenario(file));
          setScenarioName(file.name.slice(0, -5));
          return;
        }

        const lines = await readLinesFromFile(file);
        if (lines.length === 0) return;

        const loadedQueries = lines.map((text) => ({
          uid: makeUid(),
          text,
        }));
        setQueries((current) => [...current, ...loadedQueries]);
        setCurrentMode(1);
        setScenarioName(null);
      } catch (error) {
        const details = error instanceof Error ? error.message : String(error);
        window.alert(t("Scenario.Read.Failed") + ": " + details);
      }
    },
    [makeUid, t],
  );

  // * Сменить язык интерфейса.
  const handleLanguageChange = useCallback(
    (event: React.ChangeEvent<HTMLSelectElement>): void => {
      setLanguage(event.target.value as Language);
    },
    [setLanguage],
  );

  // * Параметры главного окна: исходный размер 1500×700, минимальный 900×500.
  // * Цвет фона окна задаётся в CSS; заголовок документа — по текущему языку.
  return (
    <div className="flex h-screen min-w-225 min-h-125 flex-col overflow-hidden bg-[#e8e8e8] font-sans text-[13px] text-[#111]">
      <StatusBar currentMode={MODES[currentMode]} queryCount={queries.length} />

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
        <ViewResponse
          answer={currentResponse}
          textareaRef={responseRef}
          onCopyRequested={() => {
            void copyToClipboard(currentResponse);
          }}
        />

        <UserQueries
          queries={queries}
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
          title={t("Clear.Tip")}
          onClick={clearAll}
        >
          {t("Clear.Btn")}
        </button>
      </div>

      <HotkeyBar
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
        accept=".csv,.txt,.json,text/csv,text/plain,application/json"
        hidden
        onChange={(event) => {
          void handleLoadFile(event);
        }}
      />

      {!backendReady && (
        <BackendStartupModal
          progress={backendProgress}
          onReconnect={() => backendConnectionRef.current?.reconnect()}
          onRetry={() => {
            setBackendProgress({
              status: "starting",
              message: t("Backend.Startup.Retrying"),
            });
            void backend.retryBackend().catch((error) => {
              setBackendProgress({
                status: "failed",
                message: t("Backend.Startup.FailedTitle"),
                error:
                  error instanceof Error ? error.message : "Неизвестная ошибка",
              });
            });
          }}
        />
      )}

      {showExitDialog && (
        <dialog
          className="fixed inset-0 z-1000 flex items-center justify-center bg-black/35"
          aria-modal="true"
        >
          <div className="min-w-80 rounded-sm border border-[#999] bg-[#f2f2f2] p-4 shadow-xl">
            <div className="mb-4 text-sm font-semibold text-[#111]">
              {t("Exit.Question")}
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
                {t("Dialog.Yes")}
              </button>
              <button
                type="button"
                className="h-7 cursor-pointer rounded-sm border border-[#bdbdbd] bg-[#f6f6f6] px-3 text-[13px] text-[#111] hover:bg-[#e6e6e6] disabled:cursor-wait disabled:opacity-60"
                autoFocus
                onClick={() => setShowExitDialog(false)}
              >
                {t("Dialog.No")}
              </button>
            </div>
          </div>
        </dialog>
      )}
    </div>
  );
}

// * Режимы генерации (создать один / создать массово).
const MODES: Record<number, TranslationKey> = {
  0: "Mode.CreateOne",
  1: "Mode.CreateSome",
};

// * Число доступных режимов работы.
const MODES_LENGTH = Object.keys(MODES).length;
