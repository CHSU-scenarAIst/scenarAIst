import type React from "react";
import { type Language, tr } from "../localization";

interface AgentResponseProps {
  answer: string;
  language: Language;
  textareaRef: React.RefObject<HTMLTextAreaElement | null>;
  onCopyRequested: () => void;
}

export const AgentResponse: React.FC<AgentResponseProps> = ({
  answer,
  language,
  textareaRef,
  onCopyRequested,
}) => {
  return (
    <div className="pane">
      <div className="pane-header">
        <span className="pane-title">{tr("Response.Title", language)}</span>
        <button
          type="button"
          className="tool-button"
          title={tr("Query.Copy.Tip", language)}
          onClick={onCopyRequested}
        >
          {tr("Query.Copy.Text", language)}
        </button>
      </div>
      <textarea
        ref={textareaRef}
        className="response-textarea"
        readOnly
        value={answer}
        aria-label={tr("Response.Title", language)}
      />
    </div>
  );
};
