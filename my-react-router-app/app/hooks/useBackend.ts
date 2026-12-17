// ! """Интерфейс заглушек прикладных операций пользовательского интерфейса."""

import { useMemo } from "react";

export interface CsvParseResult {
  task: string;
  minSteps: string;
  instruct: string;
}

export interface BackendApi {
  // * Разобрать пользовательскую строку CSV.
  readAsCSV: (text: string) => CsvParseResult;
  // * Прочитать существующий сценарий по имени или пути.
  readAsBackRequest: (task: string) => string | null;
  // * Создать один сценарий. Сейчас возвращает демонстрационный ответ.
  createOne: (
    uid: string,
    task: string,
    minSteps: string,
    instruct: string,
  ) => Promise<string>;
  // * Скопировать текст в буфер обмена.
  copyToClipboard: (text: string) => Promise<void>;
  // * Прочитать текст из буфера обмена.
  clipboardText: () => Promise<string>;
};

// * Разобрать одну строку CSV, включая кавычки и экранированные кавычки.
function parseCsvRecord(value: string): string[] {
  const fields: string[] = [];
  let field = "";
  let quoted = false;

  for (let index = 0; index < value.length; index += 1) {
    const character = value[index];

    if (quoted) {
      if (character === '"' && value[index + 1] === '"') {
        field += '"';
        index += 1;
      } else if (character === '"') {
        quoted = false;
      } else {
        field += character;
      }
    } else if (character === '"' && field.length === 0) {
      quoted = true;
    } else if (character === ",") {
      fields.push(field.trim());
      field = "";
    } else if (character === "\n" || character === "\r") {
      break;
    } else {
      field += character;
    }
  }

  fields.push(field.trim());
  return fields;
}

// * Симуляция ответа агента вместо вызова Python-ядра.
async function simulateAgentResponse(
  uid: string,
  task: string,
  minSteps: string,
  instruct: string,
): Promise<string> {
  await new Promise<void>((resolve) => window.setTimeout(resolve, 600));

  return [
    "Демонстрационный ответ",
    "",
    `ID: ${uid}`,
    `Задача: ${task}`,
    `Минимум шагов: ${minSteps}`,
    `Инструкция: ${instruct || "(не задана)"}`,
    "",
    "Это заглушка интерфейса. Запрос не отправлялся в Python-ядро.",
  ].join("\n");
}

// * Хук предоставляет локальные заглушки интерфейса без сетевых вызовов.
export function useBackend(): BackendApi {
  return useMemo(
    () => ({
      readAsCSV(text: string): CsvParseResult {
        const [task = "", rawMinSteps = "", instruct = ""] =
          parseCsvRecord(text);
        const minSteps = /^-?\d+$/.test(rawMinSteps) ? rawMinSteps : "-1";

        return { task, minSteps, instruct };
      },

      // * Заглушка: чтение существующего сценария не подключено.
      readAsBackRequest(task: string): string | null {
        void task;
        return null;
      },

      // * Заглушка: реальный агент не вызывается.
      createOne(
        uid: string,
        task: string,
        minSteps: string,
        instruct: string,
      ): Promise<string> {
        return simulateAgentResponse(uid, task, minSteps, instruct);
      },

      async copyToClipboard(text: string): Promise<void> {
        await navigator.clipboard.writeText(text);
      },

      async clipboardText(): Promise<string> {
        return navigator.clipboard.readText();
      },
    }),
    [],
  );
}
