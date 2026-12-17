// ! """Управление пользовательским интерфейсом, бизнес-логика."""
// * Перенесено из Main.qml — главный компонент приложения

import { useState, useCallback, useEffect } from "react";
import { tr, setLanguage, getLanguage } from "~/translations";
import { useBackend, type QueryField } from "~/hooks/useBackend";
import { StatusBar } from "~/components/StatusBar";
import { HotkeyBar } from "~/components/HotkeyBar";
import { AgentResponse } from "~/components/AgentResponse";
import { UserQueries } from "~/components/UserQueries";

// * Режимы генерации (создать один / создать массово).
const modes: Record<number, string> = {
    0: "Mode.CreateOne",
    1: "Mode.CreateSome",
};

export function App(): JSX.Element {
    const backend = useBackend();

    // * Текущий режим работы программы.
    const [currentMode, setCurrentMode] = useState<number>(0);
    // * Текущий ответ агента.
    const [currentResponse, setCurrentResponse] = useState<string>("");
    // * Список пользовательских запросов.
    const [queries, setQueries] = useState<QueryField[]>([]);
    // * Текущий язык интерфейса.
    const [language, setLanguageState] = useState<string>(getLanguage());

    // * Получить метку текущего режима.
    const modeLabel = modes[currentMode] || "";

    // * Отправить задачи на обработку (перенесено из Main.qml function send()).
    const send = useCallback(async () => {
        if (currentMode === 0 || currentMode === 2) {
            const field = queries[0];
            if (field) {
                const { task, minSteps, instruct } = backend.readAsCSV(field.text);
                const backRequest = backend.readAsBackRequest(task);
                const finalTask = backRequest || task;
                await backend.createOne(field.uid, finalTask, minSteps, instruct);
            }
        } else {
            const fields = queries.filter((f) => f.text.trim() !== "");
            for (const field of fields) {
                const { task, minSteps, instruct } = backend.readAsCSV(field.text);
                const backRequest = backend.readAsBackRequest(task);
                const finalTask = backRequest || task;
                await backend.createOne(field.uid, finalTask, minSteps, instruct);
            }
        }
    }, [currentMode, queries, backend]);

    // * Очистить ответы и запросы.
    const clearAll = useCallback(() => {
        setCurrentResponse("");
        setQueries([]);
    }, []);

    // * Добавить новый запрос.
    const addQuery = useCallback((text: string) => {
        const newField: QueryField = {
            uid: `_newId_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
            text,
        };
        setQueries((prev) => [...prev, newField]);
    }, []);

    // * Удалить запрос по UID.
    const removeByUid = useCallback((uid: string) => {
        setQueries((prev) => prev.filter((q) => q.uid !== uid));
    }, []);

    // * Обновить текст запроса.
    const updateText = useCallback((uid: string, text: string) => {
        setQueries((prev) =>
            prev.map((q) => (q.uid === uid ? { ...q, text } : q))
        );
    }, []);

    // * Удалить последний запрос.
    const removeLast = useCallback(() => {
        setQueries((prev) => prev.slice(0, -1));
    }, []);

    // * Копировать ответ или выделение в буфер обмена.
    const copyResponseOrSelection = useCallback(async () => {
        // * Проверить выделение в текущем элементе с фокусом.
        const selection = window.getSelection();
        if (selection && selection.toString().trim()) {
            try {
                await navigator.clipboard.writeText(selection.toString());
            } catch {
                // * Копирование не удалось.
            }
            return;
        }

        // * Копировать весь ответ агента.
        if (currentResponse) {
            await backend.copyToClipboard(currentResponse);
        }
    }, [currentResponse, backend]);

    // * Вставить текст из буфера обмена.
    const pasteFromClipboard = useCallback(async () => {
        const clip = await backend.clipboardText();
        if (!clip) return;

        // * Вставить в фокусированный элемент или добавить новый запрос.
        const activeEl = document.activeElement;
        if (
            activeEl &&
            (activeEl.tagName === "INPUT" ||
                activeEl.tagName === "TEXTAREA" ||
                activeEl.isContentEditable)
        ) {
            const input = activeEl as HTMLInputElement | HTMLTextAreaElement;
            const start = input.selectionStart ?? input.value.length;
            input.value =
                input.value.slice(0, start) +
                clip +
                input.value.slice(start);
            input.selectionStart = input.selectionEnd = start + clip.length;
            input.dispatchEvent(new Event("change", { bubbles: true }));
        } else {
            addQuery(clip);
        }
    }, [backend, addQuery]);

    // * Обработка горячих клавиш (перенесено из HotkeyBar.qml Instantiator + Shortcut).
    useEffect(() => {
        const handleKeyDown = (e: KeyboardEvent) => {
            const ctrl = e.ctrlKey || e.metaKey;
            if (!ctrl) return;

            switch (e.key.toLowerCase()) {
                case " ": // Ctrl+Space — отправить
                    e.preventDefault();
                    send();
                    break;
                case "v": // Ctrl+V — вставить
                    e.preventDefault();
                    pasteFromClipboard();
                    break;
                case "m": // Ctrl+M — сменить режим
                    e.preventDefault();
                    setCurrentMode((prev) => (prev + 1) % Object.keys(modes).length);
                    break;
                case "c": // Ctrl+C — копировать
                    e.preventDefault();
                    copyResponseOrSelection();
                    break;
                case "s": // Ctrl+S — сохранить
                    e.preventDefault();
                    // * Заглушка: в реальном приложении открыть диалог сохранения.
                    alert(tr("Save.Response"));
                    break;
                case "e": // Ctrl+E — новая задача
                    e.preventDefault();
                    addQuery("");
                    break;
                case "d": // Ctrl+D — удалить последнюю
                    e.preventDefault();
                    removeLast();
                    break;
                case "l": // Ctrl+L — загрузить из файла
                    e.preventDefault();
                    // * Заглушка: в реальном приложении открыть диалог загрузки.
                    alert(tr("Load.Tasks"));
                    break;
                case "q": // Ctrl+Q — выход
                    e.preventDefault();
                    if (confirm(tr("Exit.Question"))) {
                        window.close();
                    }
                    break;
                default:
                    break;
            }
        };

        document.addEventListener("keydown", handleKeyDown);
        return () => document.removeEventListener("keydown", handleKeyDown);
    }, [send, pasteFromClipboard, copyResponseOrSelection, addQuery, removeLast]);

    // * Сменить язык (перенесено из ComboBox onActivated в Main.qml).
    const handleLanguageChange = useCallback(
        (index: number) => {
            const lang = index === 0 ? "ru" : "en";
            setLanguage(lang);
            setLanguageState(lang);
        },
        []
    );

    // * Текущий индекс языка в ComboBox.
    const languageIndex = language === "ru" ? 0 : 1;

    return (
        // ! [AI Note] Секция не_добавлять_в / удалить_из документации
        // * Свойства окна (перенесено из Main.qml properties).
        <div
            className="flex flex-col h-screen"
            style={{
                // * title: Localization.tr("Main.Title")
                // * width: 1500, height: 700
                // * minimumWidth: 900, minimumHeight: 500
                // * color: "#e8e8e8"
                backgroundColor: "#e8e8e8",
                minWidth: "900px",
                minHeight: "500px",
            }}
        >
            {/* * ColumnLayout — основной контейнер */}
            <div className="flex flex-col h-full">
                {/* * StatusBar */}
                <StatusBar currentMode={modeLabel} queryCount={queries.length} />

                {/* * ComboBox — выбор языка (Русский / English) */}
                <div className="flex justify-end px-2 py-1">
                    <select
                        className="border border-gray-300 rounded px-2 py-0.5 text-sm bg-white"
                        value={languageIndex}
                        onChange={(e) => handleLanguageChange(Number(e.target.value))}
                    >
                        <option value={0}>Русский</option>
                        <option value={1}>English</option>
                    </select>
                </div>

                {/* * RowLayout — основной контент (AgentResponse + UserQueries) */}
                <div className="flex-1 flex gap-2 p-2 min-h-0">
                    <div className="flex-1 min-w-0">
                        {/* * AgentResponse */}
                        <AgentResponse
                            answer={currentResponse}
                            onCopyRequested={copyResponseOrSelection}
                        />
                    </div>
                    <div className="flex-1 min-w-0">
                        {/* * UserQueries */}
                        <UserQueries
                            queries={queries}
                            onAddQuery={addQuery}
                            onRemoveByUid={removeByUid}
                            onUpdateText={updateText}
                            onRemoveLast={removeLast}
                            onRunRequested={send}
                        />
                    </div>
                </div>

                {/* * RowLayout — кнопка Clear */}
                <div className="flex justify-end px-2 pt-1">
                    <button
                        className="px-3 py-0.5 text-sm border border-gray-300 rounded hover:bg-gray-200"
                        onClick={clearAll}
                        title={tr("Clear.Tip")}
                    >
                        {tr("Clear.Btn")}
                    </button>
                </div>

                {/* * HotkeyBar */}
                <HotkeyBar
                    onLoad={() => alert(tr("Load.Tasks"))}
                    onMode={() =>
                        setCurrentMode((prev) => (prev + 1) % Object.keys(modes).length)
                    }
                    onSave={() => alert(tr("Save.Response"))}
                    onSend={send}
                    onAdd={() => addQuery("")}
                    onDelete={removeLast}
                    onExit={() => {
                        if (confirm(tr("Exit.Question"))) {
                            window.close();
                        }
                    }}
                    onPaste={pasteFromClipboard}
                    onCopy={copyResponseOrSelection}
                    onScrollUp={() => {
                        const el = document.querySelector("[class*='overflow-auto']");
                        if (el) el.scrollTop -= 60;
                    }}
                    onScrollDown={() => {
                        const el = document.querySelector("[class*='overflow-auto']");
                        if (el) el.scrollTop += 60;
                    }}
                />
            </div>
        </div>
    );
}
