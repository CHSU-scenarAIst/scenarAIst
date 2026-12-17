import type React from "react";
import { type Language, tr } from "../localization";

interface StatusBarProps {
  currentMode: string;
  queryCount: number;
  language: Language;
}

export const StatusBar: React.FC<StatusBarProps> = ({ currentMode, queryCount, language }) => {
  const modeText = `${tr("Hotkeys.Mode", language)}: ${tr(currentMode, language)}`;
  const queryText = `${tr("Query.Count", language)}: ${queryCount}`;

  return (
    <div className="status-bar">
      {modeText} &nbsp;&nbsp;|&nbsp;&nbsp; {queryText}
    </div>
  );
};
