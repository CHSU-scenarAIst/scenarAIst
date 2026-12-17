// ! """Backend API stubs. Заглушки вместо реальных вызовов Python-ядра."""

import { useState, useCallback, useEffect, useRef } from "react";
import { tr } from "~/translations";

// * Структура задачи (запроса пользователя).
export interface QueryField {
    uid: string;
    text: string;
}

// * Результат разбора CSV-строки.
export interface CsvParseResult {
    task: string;
    minSteps: string;
    instruct: string;
}

// * Интерфейс бэкенд-хука.
export interface BackendApi {
    // * Копировать текст в буфер обмена.
    copyToClipboard: (text: string) => Promise<void>;
    // * Прочитать строки из файла.
    readLinesFromFile: (path: string) => Promise<string[]>;
    // * Сохранить ответ агента.
    save: (folder: string, uid: string, response: string) => Promise<void>;
    // * Прочитать CSV-строку.
    readAsCSV: (text: string) => CsvParseResult;
    // * Прочитать back-request.
    readAsBackRequest: (task: string) => string | null;
    // * Создать один запрос на обработку.
    createOne: (
        uid: string,
        task: string,
        minSteps: string,
        instruct: string
    ) => Promise<void>;
    // * Прочитать текст из буфера обмена.
    clipboardText: () => Promise<string>;
}

// * Симуляция ответа агента (заглушка).
async function simulateAgentResponse(
    uid: string,
    task: string,
    minSteps: string,
    instruct: string,
    onResponseReady: (
        uid: string,
        response: string,
        writeResponse: boolean
    ) => void
): Promise<void> {
    // * Имитация задержки обработки (1.5 секунды).
    await new Promise((resolve) => setTimeout(resolve, 1500));

    // * Заглушка ответа — генерируем тестовый ответ вместо реального вызова агента.
    const response = `[AI Note] Заглушка ответа агента.\n\nTask: ${task}\nMin steps: ${minSteps}\nInstruction: ${instruct || "(не задано)"}\n\nЭто заглушка вместо реального вызова Python-ядра. Для подключения реального агента замените этот метод на вызов backend.createOne().`;

    // * Симуляция обратного вызова onResponseReady из QML Connections.
    onResponseReady(uid, response, true);
}

// * Реализация бэкенда-заглушки.
const backendApi: BackendApi = {
    // * Копировать текст в буфер обмена (заглушка).
    async copyToClipboard(text: string): Promise<void> {
        try {
            await navigator.clipboard.writeText(text);
        } catch {
            // ? сообщение об ошибке на экран пользователя, текст из перевода
            console.warn("Clipboard write failed:", text);
        }
    },

    // * Прочитать строки из файла (заглушка — возвращает пустой массив).
    async readLinesFromFile(path: string): Promise<string[]> {
        // ? сообщение об ошибке на экран пользователя, текст из перевода
        console.warn("readLinesFromFile stub called with path:", path);
        return [];
    },

    // * Сохранить ответ агента (заглушка).
    async save(folder: string, uid: string, response: string): Promise<void> {
        // ? сообщение об ошибке на экран пользователя, текст из перевода
        console.warn("save stub called:", { folder, uid, responseLength: response.length });
    },

    // * Прочитать CSV-строку (заглушка).
    readAsCSV(text: string): CsvParseResult {
        // * Разбор формат: "task|minSteps|instruct" или просто "task".
        const parts = text.split("|").map((p) => p.trim());
        return {
            task: parts[0] || text,
            minSteps: parts[1] || "1",
            instruct: parts[2] || "",
        };
    },

    // * Прочитать back-request (заглушка — всегда null).
    readAsBackRequest(task: string): string | null {
        // * По умолчанию back-request не поддерживается в заглушке.
        return null;
    },

    // * Создать один запрос на обработку (заглушка с симуляцией ответа).
    async createOne(
        uid: string,
        task: string,
        minSteps: string,
        instruct: string
    ): Promise<void> {
        // * Симуляция асинхронной обработки агентом.
        await simulateAgentResponse(uid, task, minSteps, instruct, (uid, response, writeResponse) => {
            // * Этот callback вызывается из simulateAgentResponse.
            // * В реальном приложении здесь был бы вызов onUpdate.
            void uid;
            void response;
            void writeResponse;
        });
    },

    // * Прочитать текст из буфера обмена (заглушка).
    async clipboardText(): Promise<string> {
        try {
            const text = await navigator.clipboard.readText();
            return text;
        } catch {
            // ? сообщение об ошибке на экран пользователя, текст из перевода
            console.warn("Clipboard read failed");
            return "";
        }
    },
};

// * Хук для работы с бэкендом.
// * Перенесено из Main.qml handlerBackend / QtBackend.
export function useBackend(): BackendApi {
    return backendApi;
}
