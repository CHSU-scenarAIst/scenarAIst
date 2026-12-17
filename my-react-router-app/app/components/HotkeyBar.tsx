// ! """ГорячиеКлавиши. Компонент отображения и обработки сочетаний горячих клавиш."""
// * Перенесено из HotkeyBar.qml

import { tr } from "~/translations";

interface HotkeyBinding {
    // * Строковое представление клавиши (например "^Space").
    view: string;
    // * Метка для отображения.
    label: string;
}

interface HotkeyBarProps {
    // * Обработчик события загрузки задач из файла.
    onLoad: () => void;
    // * Обработчик события смены режима работы.
    onMode: () => void;
    // * Обработчик события сохранения ответа агента в файл.
    onSave: () => void;
    // * Обработчик события запуска обработчика задач.
    onSend: () => void;
    // * Обработчик события добавления задачи.
    onAdd: () => void;
    // * Обработчик события удаления задачи.
    onDelete: () => void;
    // * Обработчик события выхода из приложения.
    onExit: () => void;
    // * Обработчик события вставки из буфера.
    onPaste: () => void;
    // * Обработчик события копирования.
    onCopy: () => void;
    // * Обработчик события прокрутки вверх.
    onScrollUp: () => void;
    // * Обработчик события прокрутки вниз.
    onScrollDown: () => void;
}

// * Список горячих клавиш (перенесено из QML bindings).
const hotkeyBindings: HotkeyBinding[] = [
    { view: "^Space", label: tr("Hotkeys.Send") },
    { view: "^V", label: tr("Hotkeys.Insert") },
    { view: "^M", label: tr("Hotkeys.Mode") },
    { view: "^C", label: tr("Hotkeys.Copy") },
    { view: "^S", label: tr("Hotkeys.Save") },
    { view: "^E", label: tr("Hotkeys.New") },
    { view: "^D", label: tr("Hotkeys.Delete") },
    { view: "^L", label: tr("Hotkeys.Load") },
    { view: "^Q", label: tr("Hotkeys.Exit") },
    { view: "↑", label: tr("Hotkeys.Scroll.Up") },
    { view: "↓", label: tr("Hotkeys.Scroll.Down") },
];

export function HotkeyBar({
    onLoad,
    onMode,
    onSave,
    onSend,
    onAdd,
    onDelete,
    onExit,
    onPaste,
    onCopy,
    onScrollUp,
    onScrollDown,
}: HotkeyBarProps): JSX.Element {
    // * Обработчики горячих клавиш (по порядку из bindings).
    const handlers = [onSend, onPaste, onMode, onCopy, onSave, onAdd, onDelete, onLoad, onExit, onScrollUp, onScrollDown];

    // * [AI Note] Секция не_добавлять_в / удалить_из документации
    return (
        <div className="h-[30px] bg-black text-gray-400 flex items-center px-2 text-xs gap-4 overflow-x-auto">
            {hotkeyBindings.map((binding, i) => (
                <div key={i} className="flex items-center gap-1.5 whitespace-nowrap">
                    <span className="font-bold text-white">{binding.view}</span>
                    <span>{binding.label}</span>
                </div>
            ))}
        </div>
    );
}
