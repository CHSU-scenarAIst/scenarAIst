// ! """ГорячиеКлавиши. Компонент отображения и обработки сочетаний горячих клавиш."""
// TODO Проверить.

import type React from "react";
import { useI18n } from "../i18n/i18n-helper";
import { useEffect, useMemo } from "react";

// * Отображает подсказки сочетаний горячих клавиш и регистрирует их обработчики.
export function HotkeyBar({
  // * Обработчик события загрузки задач из файла.
  onLoad,
  // * Обработчик события смены режима работы.
  onMode,
  // * Обработчик события сохранения ответа агента в файл.
  onSave,
  // * Обработчик события запуска обработки задач.
  onSend,
  // * Обработчик события добавления задачи.
  onAdd,
  // * Обработчик события удаления задачи.
  onDelete,
  // * Обработчик события выхода из приложения.
  onExit,
  // ! [AI Note] Секция не_добавлять_в / удалить_из diagrammy
  // * Обработчик события вставки из буфера обмена.
  onPaste,
  // * Обработчик события копирования.
  onCopy,
  // * Обработчик события прокрутки вверх.
  onScrollUp,
  // * Обработчик события прокрутки вниз.
  onScrollDown,
  disabled = false,
}: Readonly<HotkeyBarProps>): React.JSX.Element {
  const { t } = useI18n();
  const bindings = useMemo<HotkeyBinding[]>(
    () => [
      {
        key: "Space",
        view: "^Space",
        label: t("Hotkeys.Send"),
        handler: onSend,
        withModifier: true,
      },
      {
        key: "KeyV",
        view: "^V",
        label: t("Hotkeys.Insert"),
        handler: onPaste,
        withModifier: true,
      },
      {
        key: "KeyM",
        view: "^M",
        label: t("Hotkeys.Mode"),
        handler: onMode,
        withModifier: true,
      },
      {
        key: "KeyC",
        view: "^C",
        label: t("Hotkeys.Copy"),
        handler: onCopy,
        withModifier: true,
      },
      {
        key: "KeyS",
        view: "^S",
        label: t("Hotkeys.Save"),
        handler: onSave,
        withModifier: true,
      },
      {
        key: "KeyE",
        view: "^E",
        label: t("Hotkeys.New"),
        handler: onAdd,
        withModifier: true,
      },
      {
        key: "KeyD",
        view: "^D",
        label: t("Hotkeys.Delete"),
        handler: onDelete,
        withModifier: true,
      },
      {
        key: "KeyL",
        view: "^L",
        label: t("Hotkeys.Load"),
        handler: onLoad,
        withModifier: true,
      },
      {
        key: "KeyQ",
        view: "^Q",
        label: t("Hotkeys.Exit"),
        handler: onExit,
        withModifier: true,
      },
      {
        key: "ArrowUp",
        view: "↑",
        label: t("Hotkeys.Scroll.Up"),
        handler: onScrollUp,
        withModifier: false,
      },
      {
        key: "ArrowDown",
        view: "↓",
        label: t("Hotkeys.Scroll.Down"),
        handler: onScrollDown,
        withModifier: false,
      },
    ],
    [
      t,
      onAdd,
      onCopy,
      onDelete,
      onExit,
      onLoad,
      onMode,
      onPaste,
      onSave,
      onScrollDown,
      onScrollUp,
      onSend,
    ],
  );

  // * Обработчики горячих клавиш.
  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent): void => {
      if (disabled) return;

      const binding = bindings.find((item) => item.key === event.code);
      if (!binding) return;

      const hasModifier = event.ctrlKey || event.metaKey;
      if (binding.withModifier !== hasModifier) return;

      const target = event.target;
      const isTextInput = target instanceof HTMLInputElement;
      if (!binding.withModifier && isTextInput) return;

      event.preventDefault();
      binding.handler();
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [bindings, disabled]);

  return (
    <footer
      className="flex h-7.5 min-h-7.5 items-center gap-3 overflow-x-auto whitespace-nowrap bg-black px-2"
      aria-label={t("Hotkeys.Label")}
    >
      {bindings.map((binding) => (
        <div
          key={binding.key}
          className="inline-flex items-center gap-1 whitespace-nowrap px-0.5 text-xs"
        >
          <span className="font-bold text-white">{binding.view}</span>
          <span className="text-[#ccc]">{binding.label}</span>
        </div>
      ))}
    </footer>
  );
}

// ! [AI Note] Секция не_добавлять_в / удалить_из diagrammy

interface HotkeyBarProps {
  onLoad: () => void;
  onMode: () => void;
  onSave: () => void;
  onSend: () => void;
  onAdd: () => void;
  onDelete: () => void;
  onExit: () => void;
  onPaste: () => void;
  onCopy: () => void;
  onScrollUp: () => void;
  onScrollDown: () => void;
  disabled?: boolean;
}

interface HotkeyBinding {
  key: string;
  view: string;
  label: string;
  handler: () => void;
  withModifier: boolean;
}
