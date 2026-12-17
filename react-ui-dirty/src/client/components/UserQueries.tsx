import type React from "react";
import { type Language, tr } from "../localization";

export interface QueryItem {
  uid: string;
  text: string;
}

interface UserQueriesProps {
  queries: QueryItem[];
  language: Language;
  isBusy: boolean;
  lastInputRef: React.RefObject<HTMLInputElement | null>;
  onUpdateQuery: (uid: string, text: string) => void;
  onRemoveQuery: (uid: string) => void;
  onAddQuery: () => void;
  onRunRequested: () => void;
}

export const UserQueries: React.FC<UserQueriesProps> = ({
  queries,
  language,
  isBusy,
  lastInputRef,
  onUpdateQuery,
  onRemoveQuery,
  onAddQuery,
  onRunRequested,
}) => {
  return (
    <div className="pane">
      <div className="pane-header">
        <span className="pane-title">{tr("Query.Title", language)}</span>
      </div>

      <div className="queries-list">
        {queries.map((item, idx) => (
          <div key={item.uid} className="query-row">
            <input
              ref={idx === queries.length - 1 ? lastInputRef : undefined}
              type="text"
              className="query-input"
              value={item.text}
              onChange={(e) => onUpdateQuery(item.uid, e.target.value)}
              onKeyDown={(e) => {
                if (e.ctrlKey && e.code === "Space") {
                  e.preventDefault();
                  onRunRequested();
                }
              }}
            />
            <button
              type="button"
              className="query-delete-btn"
              title={tr("Query.Delete.Tip", language)}
              onClick={() => onRemoveQuery(item.uid)}
            >
              ✕
            </button>
          </div>
        ))}
      </div>

      <div className="queries-actions">
        <button
          type="button"
          className="qt-button"
          title={tr("Query.Add.Tip", language)}
          onClick={onAddQuery}
        >
          {tr("Query.Add.Text", language)}
        </button>

        <button
          type="button"
          className="qt-button"
          title={tr("Query.Send.Tip", language)}
          disabled={isBusy}
          onClick={onRunRequested}
        >
          {tr("Query.Send.Text", language)}
        </button>
      </div>
    </div>
  );
};
