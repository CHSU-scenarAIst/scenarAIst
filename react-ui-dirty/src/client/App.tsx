import type React from "react";
import { useCallback, useEffect, useRef, useState } from "react";
import { AgentResponse } from "./components/AgentResponse";
import { HotkeyBar } from "./components/HotkeyBar";
import { StatusBar } from "./components/StatusBar";
import { type QueryItem, UserQueries } from "./components/UserQueries";
import { type Language, tr } from "./localization";

const MODES: Record<number, string> = {
  0: "Mode.CreateOne",
  1: "Mode.CreateSome",
};

const MODES_LENGTH = Object.keys(MODES).length;

export const App: React.FC = () => {
  const [language, setLanguage] = useState<Language>("ru");
  const [currentMode, setCurrentMode] = useState<number>(0);
  const [currentResponse, setCurrentResponse] = useState<string>("");
  const [queries, setQueries] = useState<QueryItem[]>([]);
  const [isBusy, setIsBusy] = useState<boolean>(false);
  const [showExitDialog, setShowExitDialog] = useState<boolean>(false);

  const idCounterRef = useRef<number>(0);
  const responseRef = useRef<HTMLTextAreaElement | null>(null);
  const lastInputRef = useRef<HTMLInputElement | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    document.title = tr("Main.Title", language);
  }, [language]);

  const makeUid = useCallback(() => {
    const now = new Date();
    const pad = (n: number) => (n < 10 ? "0" : "") + n;
    const date = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
    const time = `${pad(now.getHours())}-${pad(now.getMinutes())}-${pad(now.getSeconds())}`;
    const ms = String(now.getMilliseconds()).padStart(3, "0");
    idCounterRef.current += 1;
    return `${date}_${time}-${ms}-${idCounterRef.current}`;
  }, []);

  const addQuery = useCallback(
    (text = "") => {
      const uid = makeUid();
      setQueries((prev) => [...prev, { uid, text }]);
      requestAnimationFrame(() => {
        lastInputRef.current?.focus();
      });
    },
    [makeUid],
  );

  const updateQuery = useCallback((uid: string, text: string) => {
    setQueries((prev) => prev.map((q) => (q.uid === uid ? { ...q, text } : q)));
  }, []);

  const removeByUid = useCallback((uid: string) => {
    setQueries((prev) => prev.filter((q) => q.uid !== uid));
  }, []);

  const removeLast = useCallback(() => {
    setQueries((prev) => (prev.length > 0 ? prev.slice(0, -1) : prev));
  }, []);

  const clearAll = useCallback(() => {
    setCurrentResponse("");
    setQueries([]);
  }, []);

  const copyToClipboard = useCallback(async (text: string) => {
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      // Clipboard API may require user gesture or permission in iframes
    }
  }, []);

  const copyResponseOrSelection = useCallback(() => {
    const active = document.activeElement;
    if (active instanceof HTMLTextAreaElement || active instanceof HTMLInputElement) {
      const start = active.selectionStart ?? 0;
      const end = active.selectionEnd ?? 0;
      if (end > start) {
        void copyToClipboard(active.value.slice(start, end));
        return;
      }
    }
    const winSel = window.getSelection()?.toString();
    if (winSel) {
      void copyToClipboard(winSel);
      return;
    }
    if (currentResponse) {
      void copyToClipboard(currentResponse);
    }
  }, [copyToClipboard, currentResponse]);

  const pasteFromClipboard = useCallback(async () => {
    try {
      const clip = await navigator.clipboard.readText();
      if (!clip) return;
      const active = document.activeElement;
      if (active instanceof HTMLInputElement && active.classList.contains("query-input")) {
        const start = active.selectionStart ?? active.value.length;
        const end = active.selectionEnd ?? active.value.length;
        const nextVal = active.value.slice(0, start) + clip + active.value.slice(end);
        active.value = nextVal;
        active.dispatchEvent(new Event("input", { bubbles: true }));
      } else {
        addQuery(clip);
      }
    } catch {
      // Clipboard read may be blocked by browser permissions
    }
  }, [addQuery]);

  const saveAsJson = useCallback(() => {
    const blob = new Blob([currentResponse], { type: "application/json;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${makeUid()}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  }, [currentResponse, makeUid]);

  const scrollResponseBy = useCallback((delta: number) => {
    if (responseRef.current) {
      responseRef.current.scrollTop += delta;
    }
  }, []);

  const processSingleQuery = useCallback(async (field: QueryItem) => {
    const parseRes = await fetch("/api/csv/parse", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: field.text.trim() }),
    });
    const parsed = (await parseRes.json()) as {
      task: string;
      minSteps: number;
      instruct: string;
    };

    let task = parsed.task;
    const backRes = await fetch("/api/responses/read", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ path: task }),
    });
    const backData = (await backRes.json()) as { content?: string };
    if (backData.content) {
      task = backData.content;
    }

    const invokeRes = await fetch("/api/agent/invoke", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        uid: field.uid,
        task,
        minSteps: parsed.minSteps,
        instruct: parsed.instruct,
      }),
    });
    const invokeData = (await invokeRes.json()) as { uid: string; response: string };

    setQueries((prev) => prev.filter((q) => q.uid !== invokeData.uid));
    setCurrentResponse(invokeData.response);
  }, []);

  const send = useCallback(async () => {
    if (isBusy) return;

    const targets =
      currentMode === 0
        ? queries.filter((q) => q.text.trim() !== "").slice(0, 1)
        : queries.filter((q) => q.text.trim() !== "");

    if (targets.length === 0) {
      return;
    }

    setIsBusy(true);
    try {
      for (const field of targets) {
        await processSingleQuery(field);
      }
    } finally {
      setIsBusy(false);
    }
  }, [currentMode, isBusy, processSingleQuery, queries]);

  const handleLoadFile = useCallback(
    async (e: React.ChangeEvent<HTMLInputElement>) => {
      const file = e.target.files?.[0];
      e.target.value = "";
      if (!file) return;

      const text = await file.text();
      const lines = text
        .split(/\r?\n/)
        .map((line) => line.trim())
        .filter((line) => line.length > 0);

      if (lines.length === 0) return;

      const newItems = lines.map((line) => ({ uid: makeUid(), text: line }));
      setQueries((prev) => [...prev, ...newItems]);
      setCurrentMode(1);
    },
    [makeUid],
  );

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.ctrlKey && e.code === "Space") {
        e.preventDefault();
        void send();
      } else if (e.ctrlKey && e.key.toLowerCase() === "m") {
        e.preventDefault();
        setCurrentMode((prev) => (prev + 1) % MODES_LENGTH);
      } else if (e.ctrlKey && e.key.toLowerCase() === "s") {
        e.preventDefault();
        saveAsJson();
      } else if (e.ctrlKey && e.key.toLowerCase() === "e") {
        e.preventDefault();
        addQuery("");
      } else if (e.ctrlKey && e.key.toLowerCase() === "d") {
        e.preventDefault();
        removeLast();
      } else if (e.ctrlKey && e.key.toLowerCase() === "l") {
        e.preventDefault();
        fileInputRef.current?.click();
      } else if (e.ctrlKey && e.key.toLowerCase() === "q") {
        e.preventDefault();
        setShowExitDialog(true);
      } else if (e.key === "ArrowUp" && document.activeElement?.tagName !== "INPUT") {
        e.preventDefault();
        scrollResponseBy(-60);
      } else if (e.key === "ArrowDown" && document.activeElement?.tagName !== "INPUT") {
        e.preventDefault();
        scrollResponseBy(60);
      }
    };

    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [addQuery, removeLast, saveAsJson, scrollResponseBy, send]);

  return (
    <div className="app-window">
      <StatusBar
        currentMode={MODES[currentMode]}
        queryCount={queries.length}
        language={language}
      />

      <div className="language-row">
        <select
          className="language-select"
          value={language}
          onChange={(e) => setLanguage(e.target.value as Language)}
          aria-label="Language"
        >
          <option value="ru">Русский</option>
          <option value="en">English</option>
        </select>
      </div>

      <div className="main-split">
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

      <div className="clear-row">
        <button
          type="button"
          className="qt-button"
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
        onMode={() => setCurrentMode((prev) => (prev + 1) % MODES_LENGTH)}
        onCopy={copyResponseOrSelection}
        onSave={saveAsJson}
        onAdd={() => addQuery("")}
        onDelete={removeLast}
        onLoad={() => fileInputRef.current?.click()}
        onExit={() => setShowExitDialog(true)}
        onScrollUp={() => scrollResponseBy(-60)}
        onScrollDown={() => scrollResponseBy(60)}
      />

      <input
        ref={fileInputRef}
        type="file"
        accept=".csv,.txt,.json,text/csv,text/plain"
        style={{ display: "none" }}
        onChange={(e) => {
          void handleLoadFile(e);
        }}
      />

      {showExitDialog && (
        <div className="modal-overlay" role="dialog" aria-modal="true">
          <div className="modal-dialog">
            <div className="modal-title">{tr("Exit.Question", language)}</div>
            <div className="modal-buttons">
              <button
                type="button"
                className="qt-button"
                onClick={() => {
                  clearAll();
                  setShowExitDialog(false);
                }}
              >
                {tr("Dialog.Yes", language)}
              </button>
              <button
                type="button"
                className="qt-button"
                autoFocus
                onClick={() => setShowExitDialog(false)}
              >
                {tr("Dialog.No", language)}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
