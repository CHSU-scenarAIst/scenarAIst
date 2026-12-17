// ! """Клиентский API пользовательского интерфейса для HTTP backend."""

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
  readAsBackRequest: (task: string) => Promise<string | null>;
  // * Создать один сценарий.
  createOne: (
    uid: string,
    task: string,
    minSteps: string,
    instruct: string,
  ) => Promise<string>;
  // ! [AI Note] Секция не_добавлять_в / удалить_из документации
  copyToClipboard: (text: string) => Promise<void>;
  clipboardText: () => Promise<string>;
}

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

// * Хук связывает интерфейс с FastAPI и предоставляет операции буфера обмена.
export function useBackend(): BackendApi {
  return useMemo(
    () => ({
      readAsCSV(text: string): CsvParseResult {
        const [task = "", rawMinSteps = "", instruct = ""] =
          parseCsvRecord(text);
        const minSteps = /^-?\d+$/.test(rawMinSteps) ? rawMinSteps : "-1";

        return { task, minSteps, instruct };
      },

      // * Попытаться прочитать существующий JSON-сценарий через FastAPI.
      async readAsBackRequest(path: string): Promise<string | null> {
        const response = await fetch("/api/scenarios/read", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({ path }),
        });

        if (response.status === 404) {
          return null;
        }

        const body = await response.text();
        if (!response.ok) {
          throw new Error(body || `Ошибка backend: HTTP ${response.status}`);
        }

        return body;
      },

      // * Отправить задачу агенту через FastAPI.
      async createOne(
        _uid: string,
        task: string,
        minSteps: string,
        instruct: string,
      ): Promise<string> {
        const response = await fetch("/api/scenarios/generate", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            task,
            min_steps: Number(minSteps),
            instruct,
          }),
        });

        const body = await response.text();
        if (!response.ok) {
          throw new Error(body || `Ошибка backend: HTTP ${response.status}`);
        }

        return body;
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
