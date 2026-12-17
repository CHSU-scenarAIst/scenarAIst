import type React from "react";
import { type Language, tr } from "../localization";

interface HotkeyBinding {
  view: string;
  labelKey: string;
  onClick: () => void;
}

interface HotkeyBarProps {
  language: Language;
  onSend: () => void;
  onPaste: () => void;
  onMode: () => void;
  onCopy: () => void;
  onSave: () => void;
  onAdd: () => void;
  onDelete: () => void;
  onLoad: () => void;
  onExit: () => void;
  onScrollUp: () => void;
  onScrollDown: () => void;
}

export const HotkeyBar: React.FC<HotkeyBarProps> = ({
  language,
  onSend,
  onPaste,
  onMode,
  onCopy,
  onSave,
  onAdd,
  onDelete,
  onLoad,
  onExit,
  onScrollUp,
  onScrollDown,
}) => {
  const bindings: HotkeyBinding[] = [
    { view: "^Space", labelKey: "Hotkeys.Send", onClick: onSend },
    { view: "^V", labelKey: "Hotkeys.Insert", onClick: onPaste },
    { view: "^M", labelKey: "Hotkeys.Mode", onClick: onMode },
    { view: "^C", labelKey: "Hotkeys.Copy", onClick: onCopy },
    { view: "^S", labelKey: "Hotkeys.Save", onClick: onSave },
    { view: "^E", labelKey: "Hotkeys.New", onClick: onAdd },
    { view: "^D", labelKey: "Hotkeys.Delete", onClick: onDelete },
    { view: "^L", labelKey: "Hotkeys.Load", onClick: onLoad },
    { view: "^Q", labelKey: "Hotkeys.Exit", onClick: onExit },
    { view: "↑", labelKey: "Hotkeys.Scroll.Up", onClick: onScrollUp },
    { view: "↓", labelKey: "Hotkeys.Scroll.Down", onClick: onScrollDown },
  ];

  return (
    <div className="hotkey-bar">
      {bindings.map((b) => (
        <button
          key={b.view}
          type="button"
          className="hotkey-item"
          onClick={b.onClick}
        >
          <span className="hotkey-key">{b.view}</span>
          <span className="hotkey-label">{tr(b.labelKey, language)}</span>
        </button>
      ))}
    </div>
  );
};
