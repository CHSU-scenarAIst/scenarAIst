// ! """ОтветАгента. Компонент отображения ответов агента-Сценариста."""
// * Перенесено из AgentResponse.qml

import { tr } from "~/translations";

interface AgentResponseProps {
    // * Ответ агента.
    answer: string;
    // * Сигнал запроса копирования.
    onCopyRequested: () => void;
}

export function AgentResponse({ answer, onCopyRequested }: AgentResponseProps): JSX.Element {
    return (
        <div className="flex flex-col border border-gray-300 bg-white rounded overflow-hidden">
            {/* * Заголовок секции */}
            <div className="h-[28px] bg-[#f2f2f2] border-b border-gray-300 flex items-center px-2">
                <span className="font-bold text-sm">{tr("Response.Title")}</span>
                <div className="flex-1" />
                <button
                    className="text-lg leading-none hover:opacity-70 ml-2"
                    onClick={onCopyRequested}
                    title={tr("Query.Copy.Tip")}
                >
                    {tr("Query.Copy.Text")}
                </button>
            </div>

            {/* * Область отображения ответа с прокруткой */}
            <div className="flex-1 overflow-auto">
                <pre className="p-2 text-sm whitespace-pre-wrap break-words min-h-full bg-white text-gray-800">
                    {answer || "\u00A0"}
                </pre>
            </div>
        </div>
    );
}
