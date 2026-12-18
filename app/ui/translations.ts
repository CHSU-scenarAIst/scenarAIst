// ! [AI Note] Секция не_добавлять_в / удалить_из документации этот компонент и все его связи целиком
// TODO как делают в рекальных проектах?

export type Language = "ru" | "en";
// TODO Метод setLanguage чтобы не передавать каждый раз Language который уже известен здесь

const TRANSLATIONS: Record<string, Record<Language, string>> = {
  "Main.Title": {
    en: "scenarAIst",
    ru: "СценарИИст",
  },
  "Response.Title": {
    en: "Model Responses",
    ru: "Ответы LLM",
  },
  "Query.Count": {
    en: "Queries",
    ru: "Запросов",
  },
  "Query.Title": {
    en: "User Queries",
    ru: "Запросы пользователя",
  },
  "Clear.Btn": {
    en: "Clear",
    ru: "Очистить",
  },
  "Clear.Tip": {
    en: "Clear LLM responses and user queries",
    ru: "Очистить ответы LLM и запросы пользователя",
  },
  "Save.Response": {
    en: "Save LLM response as JSON",
    ru: "Сохранить ответ LLM в JSON",
  },
  "Load.Tasks": {
    en: "Load tasks from file (1 task = 1 line)",
    ru: "Загрузить задачи из файла (1 задача = 1 строка)",
  },
  "Exit.Question": {
    en: "Are you sure you want to exit?",
    ru: "Вы уверены, что хотите выйти?",
  },
  "Hotkeys.Send": {
    en: "Send",
    ru: "Отправить",
  },
  "Hotkeys.Insert": {
    en: "Insert",
    ru: "Вставить",
  },
  "Hotkeys.Mode": {
    en: "Mode",
    ru: "Режим",
  },
  "Hotkeys.Copy": {
    en: "Copy",
    ru: "Копировать",
  },
  "Hotkeys.Save": {
    en: "Save as JSON...",
    ru: "Сохранить как JSON...",
  },
  "Hotkeys.Scroll.Up": {
    en: "Scroll Up",
    ru: "Вверх",
  },
  "Hotkeys.Scroll.Down": {
    en: "Scroll Down",
    ru: "Вниз",
  },
  "Hotkeys.New": {
    en: "Add task",
    ru: "Новая задача",
  },
  "Hotkeys.Delete": {
    en: "Delete last task",
    ru: "Удалить последнюю задачу",
  },
  "Hotkeys.Load": {
    en: "Load tasks from file",
    ru: "Загрузить задачи из файла",
  },
  "Hotkeys.Exit": {
    en: "Exit",
    ru: "Выход",
  },
  "Mode.CreateOne": {
    en: "Question & Answer",
    ru: "Вопрос–ответ",
  },
  "Mode.CreateSome": {
    en: "Bulk creation",
    ru: "Массовое создание",
  },
  "Query.Add.Text": {
    en: "+",
    ru: "+",
  },
  "Query.Add.Tip": {
    en: "Add query",
    ru: "Добавить запрос",
  },
  "Query.Delete.Tip": {
    en: "Delete query",
    ru: "Удалить запрос",
  },
  "Query.Send.Text": {
    en: "▲ Send",
    ru: "▲ Отправить",
  },
  "Query.Send.Tip": {
    en: "Send query / run pipeline",
    ru: "Отправить запрос / запустить конвейер",
  },
  "Query.Copy.Text": {
    en: "⧉",
    ru: "⧉",
  },
  "Query.Copy.Tip": {
    en: "Copy LLM response",
    ru: "Копировать ответ LLM",
  },
  "Backend.Startup.Title": {
    en: "Connecting to backend",
    ru: "Подключение к backend",
  },
  "Backend.Startup.FailedTitle": {
    en: "Backend startup failed",
    ru: "Не удалось запустить backend",
  },
  "Backend.Startup.Stage.configuration": {
    en: "Read configuration",
    ru: "Чтение файла конфигурации",
  },
  "Backend.Startup.Stage.collections": {
    en: "Process document collections",
    ru: "Обработка коллекций документов",
  },
  "Backend.Startup.Stage.agent": {
    en: "Build agent",
    ru: "Сборка агента",
  },
  "Backend.Startup.InProgress": {
    en: "In progress",
    ru: "Выполняется",
  },
  "Backend.Startup.CollectionsProgress": {
    en: "Collection processing",
    ru: "Обработка коллекций",
  },
  "Backend.Startup.Retry": {
    en: "Retry",
    ru: "Повторить",
  },
  "Dialog.Yes": {
    en: "Yes",
    ru: "Да",
  },
  "Dialog.No": {
    en: "No",
    ru: "Нет",
  },
};

export function tr(key: string, language: Language): string {
  const entry = TRANSLATIONS[key];
  if (!entry) {
    console.warn("Missing translation:", key);
    return key;
  }

  return entry[language] || entry.en || key;
}
